from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class BetoIncomingQuery(models.Model):
    """
    Lightweight pre-qualification model for inbound leads.
    A sales agent captures a quick enquiry here before it is
    promoted to a full crm.lead in the LeadMaster pipeline.

    Flow:
        IncomingQuery (beto.incoming.query)
            └─► action_convert_to_lead()
                    └─► crm.lead  (x_is_lead_pipeline = True via stage)
    """
    _name = 'beto.incoming.query'
    _description = 'Incoming Query (Pre-Lead)'
    _order = 'create_date desc'
    _rec_name = 'client_name'

    # ── Fields ────────────────────────────────────────────────────────────────

    client_name = fields.Char(
        string="Client's Name",
        required=True,
        index=True,
    )

    fiverr_inbox_link = fields.Char(
        string='Fiverr Inbox Link',
        required=True,
    )

    x_profile_id = fields.Many2one(
        'beto.crm.profile',
        string='Profile Name',
        required=True,
    )

    x_incoming_query_date = fields.Date(
        string='Query Date',
        required=True,
        default=fields.Date.context_today,
        index=True,
    )

    x_amount = fields.Float(
        string='Budget/Amount',
        default=0.0,
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id.id,
        string='Currency'
    )

    x_note = fields.Text(
        string='Initial Note',
        help='Brief note captured at first contact (max 200 chars).',
    )

    x_user_id = fields.Many2one(
        'res.users',
        string='User Name',
        default=lambda self: self.env.user,
        required=True,
        index=True,
    )

    x_method = fields.Selection(
        selection=[
            ('new_query', 'NEW QUERY'),
            ('client_message', 'Client Message'),
            ('follow_up', 'Follow up'),
            ('brief', 'Brief'),
            ('direct_order', 'Direct Order'),
            ('bid', 'Bid'),
            ('invitation', 'Invitation'),
            ('buyer_request', 'Buyer Request'),
        ],
        string='Method',
        required=True,
    )

    x_beto_status_id = fields.Many2one(
        'beto.crm.status',
        string='Status',
        required=True,
        index=True,
    )

    x_project_category_id = fields.Many2one(
        'beto.crm.project.category',
        string='Project Category',
        required=True,
        index=True,
    )

    x_profile_id_color = fields.Integer(related='x_profile_id.color', string='Profile Color', readonly=True)
    x_beto_status_id_color = fields.Integer(related='x_beto_status_id.color', string='Status Color', readonly=True)
    x_project_category_id_color = fields.Integer(related='x_project_category_id.color', string='Category Color', readonly=True)

    x_quote_link = fields.Char(string='Quote Link')
    x_quote_link_text = fields.Char(string='Quote Link Display Text')

    state = fields.Selection(
        selection=[
            ('new',       'New'),
            ('converted', 'Converted to Lead'),
            ('rejected',  'Rejected'),
        ],
        string='State',
        default='new',
        readonly=True,
        index=True,
    )

    crm_lead_id = fields.Many2one(
        'crm.lead',
        string='Linked Lead',
        readonly=True,
        help='The crm.lead record created from this query.',
    )

    # Soft-delete
    active = fields.Boolean(default=True)

    # ── Constraints & Validations ─────────────────────────────────────────────

    @api.constrains('x_incoming_query_date')
    def _check_date_not_future(self):
        for rec in self:
            if rec.x_incoming_query_date and rec.x_incoming_query_date > fields.Date.context_today(self):
                raise ValidationError("Query Date cannot be in the future.")

    @api.constrains('x_amount')
    def _check_amount_positive(self):
        for rec in self:
            if rec.x_amount < 0:
                raise ValidationError("Amount/Budget cannot be negative.")

    @api.model
    def create(self, vals):
        """Add duplicate detection: client_name + x_profile_id + x_incoming_query_date."""
        if 'client_name' in vals and 'x_profile_id' in vals and 'x_incoming_query_date' in vals:
            domain = [
                ('client_name', '=ilike', vals['client_name']),
                ('x_profile_id', '=', vals['x_profile_id']),
                ('x_incoming_query_date', '=', vals['x_incoming_query_date']),
            ]
            duplicates = self.search(domain)
            if duplicates:
                # Check for strict block parameter
                strict_block = self.env['ir.config_parameter'].sudo().get_param('leadmaster.strict_duplicate_block')
                msg = f"Potential duplicate found for '{vals['client_name']}' on this date and profile."
                if strict_block:
                    raise ValidationError(msg)
                else:
                    _logger.warning("LeadMaster: %s", msg)
        return super(BetoIncomingQuery, self).create(vals)

    @api.constrains('fiverr_inbox_link')
    def _check_fiverr_link(self):
        for rec in self:
            if rec.fiverr_inbox_link and 'fiverr.com' not in rec.fiverr_inbox_link:
                raise ValidationError(
                    "Fiverr Inbox Link must be a valid fiverr.com URL."
                )

    @api.constrains('x_beto_status_id')
    def _check_status_consistency(self):
        for rec in self:
            if rec.x_beto_status_id and rec.x_beto_status_id.x_is_lead_pipeline:
                raise ValidationError(
                    f"Status '{rec.x_beto_status_id.name}' is a Pipeline stage. "
                    "Incoming Queries must use Pre-Lead statuses."
                )

    @api.constrains('x_note')
    def _check_note_length(self):
        for rec in self:
            if rec.x_note and len(rec.x_note) > 200:
                raise ValidationError("Note cannot exceed 200 characters.")

    # ── Conversion action ─────────────────────────────────────────────────────

    def action_convert_to_lead(self):
        """
        Promote this IncomingQuery to a full crm.lead in the LeadMaster pipeline.

        Finds the first LeadMaster stage (x_is_lead_pipeline=True) and creates
        the crm.lead record pre-filled from query data.
        """
        self.ensure_one()
        if self.state == 'converted':
            raise ValidationError(
                f"Query '{self.client_name}' has already been converted to a lead."
            )

        # Find the first LeadMaster pipeline stage
        pipeline_stage = self.env['crm.stage'].search(
            [('x_is_lead_pipeline', '=', True)],
            limit=1,
            order='sequence asc',
        )
        if not pipeline_stage:
            raise ValidationError(
                "No LeadMaster pipeline stage found. "
                "Please configure at least one CRM Stage with 'Is LeadMaster Stage' enabled."
            )

        # Create the crm.lead
        lead = self.env['crm.lead'].create({
            'name': self.client_name,
            'stage_id': pipeline_stage.id,
            'user_id': self.x_user_id.id,
            'x_is_lead_pipeline': True,
            'x_fiverr_inbox_link': self.fiverr_inbox_link,
            'x_profile_id': self.x_profile_id.id,
            'x_note': self.x_note,
            'x_date_entry': fields.Date.context_today(self),
            'x_amount': self.x_amount,
            'x_method': self.x_method,
            'x_beto_status_id': False,
            'x_project_category_ids': [(6, 0, [self.x_project_category_id.id])],
            'x_quote_link': self.x_quote_link,
            'x_incoming_query_id': self.id,
            'type': 'opportunity',
        })

        # Link back + mark converted
        self.write({
            'state': 'converted',
            'crm_lead_id': lead.id,
        })

        _logger.info(
            "beto_crm: IncomingQuery #%d '%s' converted to crm.lead #%d",
            self.id, self.client_name, lead.id,
        )

        # Open the newly created lead
        return {
            'name': 'Edit Lead',
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'res_id': lead.id,
            'view_mode': 'form',
            'view_id': self.env.ref('beto_crm.view_beto_crm_lead_form').id,
            'target': 'new',
            'context': {'dialog_size': 'medium', 'beto_crm_dialog': True},
        }

    def action_reject(self):
        """Mark query as rejected (soft-close)."""
        self.write({'state': 'rejected'})

    def action_add_query_only(self):
        """Save the query/activity record and close the dialog WITHOUT converting to lead."""
        self.ensure_one()
        # The record is already created/saved because of type="object" button
        return {'type': 'ir.actions.act_window_close'}

    def action_save_and_close(self):
        """Save and close the modal."""
        return {'type': 'ir.actions.act_window_close'}
