from odoo import models, fields, api
from odoo.exceptions import ValidationError
import json
import logging

_logger = logging.getLogger(__name__)


# Fields tracked for AuditHistory snapshots
AUDIT_TRACKED_FIELDS = [
    'name', 'stage_id', 'x_profile_id', 'x_condition_id',
    'x_fiverr_inbox_link', 'x_meeting_link', 'x_quote_link',
    'x_note', 'priority', 'active',
    'x_method', 'x_beto_status_id', 'x_project_category_ids',
    'x_amount', 'x_incoming_query_id',
]


class CrmLeadExtension(models.Model):
    """
    Extends crm.lead with LeadMaster-specific fields.

    Design rules (minimum-change):
    - Reuse:  name, stage_id, priority, active, partner_id
    - Add:    x_fiverr_inbox_link, x_profile_id, x_current_condition,
              x_meeting_link, x_quote_link, x_note, x_date_entry,
              x_amount, x_incoming_query_id
    - Soft-delete: use active=False (archive), never unlink transactional records
    - Audit:  write() override triggers beto.audit.history snapshot
    """
    _inherit = 'crm.lead'

    # ── Custom Fields ────────────────────────────────────────────────────────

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
        index=True,
    )

    x_beto_status_id = fields.Many2one(
        'beto.crm.status',
        string='Status',
        index=True,
    )

    x_project_category_ids = fields.Many2many(
        'beto.crm.project.category',
        string='Project Categories',
    )

    x_fiverr_inbox_link = fields.Char(
        string='Fiverr Inbox Link',
        help='Full URL to the Fiverr inbox conversation. e.g. https://www.fiverr.com/inbox/username',
    )

    x_profile_id = fields.Many2one(
        'beto.crm.profile',
        string='Profile Name',
        ondelete='set null',
        index=True,
        help='Freelance platform profile used to contact this lead.',
    )

    x_condition_id = fields.Many2one(
        'beto.crm.condition',
        string='Condition',
        index=True,
    )

    x_condition_name = fields.Char(
        related='x_condition_id.name',
        string='Condition Name',
        store=True,
    )

    x_profile_id_color = fields.Integer(related='x_profile_id.color', string='Profile Color')
    x_condition_id_color = fields.Integer(related='x_condition_id.color', string='Condition Color')
    x_beto_status_id_color = fields.Integer(related='x_beto_status_id.color', string='Status Color')

    x_amount = fields.Float(
        string='Budget/Amount',
        default=0.0,
    )

    x_incoming_query_id = fields.Many2one(
        'beto.incoming.query',
        string='Source Query',
        readonly=True,
        index=True,
    )

    x_meeting_link = fields.Char(
        string='Meeting Link',
        help='Google Meet / Zoom link for scheduled meeting.',
    )

    x_quote_link = fields.Char(
        string='Quote Link',
        help='Link to the Google Doc / PDF quotation.',
    )

    x_note = fields.Text(
        string='Note',
        help='Short internal note (max 200 characters).',
    )

    x_date_entry = fields.Date(
        string='Date of Entry',
        default=fields.Date.context_today,
        index=True,
    )

    priority = fields.Selection(
        selection=[
            ('0', '0 Stars'),
            ('1', '1 Star'),
            ('2', '2 Stars'),
            ('3', '3 Stars'),
            ('4', '4 Stars'),
            ('5', '5 Stars'),
        ],
        string='Priority',
        default='0',
        index=True,
    )

    # ── Computed helpers ─────────────────────────────────────────────────────

    x_is_lead_pipeline = fields.Boolean(
        string='LeadMaster Pipeline',
        related='stage_id.x_is_lead_pipeline',
        store=True,
        readonly=True,
        help='True when this lead belongs to a LeadMaster pipeline stage.',
    )

    # ── Constraints ──────────────────────────────────────────────────────────

    @api.constrains('x_fiverr_inbox_link')
    def _check_fiverr_link(self):
        for rec in self:
            if rec.x_fiverr_inbox_link and 'fiverr.com' not in rec.x_fiverr_inbox_link:
                raise ValidationError(
                    "Fiverr Inbox Link must be a valid fiverr.com URL.\n"
                    f"Got: {rec.x_fiverr_inbox_link}"
                )

    @api.constrains('x_note')
    def _check_note_length(self):
        for rec in self:
            if rec.x_note and len(rec.x_note) > 200:
                raise ValidationError(
                    f"Note cannot exceed 200 characters (currently {len(rec.x_note)})."
                )

    @api.constrains('x_beto_status_id')
    def _check_status_consistency(self):
        for rec in self:
            if rec.x_is_lead_pipeline and rec.x_beto_status_id:
                if not rec.x_beto_status_id.x_is_lead_pipeline:
                    raise ValidationError(
                        f"Status '{rec.x_beto_status_id.name}' is a Pre-Lead status. "
                        "Pipeline leads must use Pipeline stages."
                    )

    # ── Audit History ─────────────────────────────────────────────────────────

    def _get_audit_snapshot(self):
        """
        Return a JSON-serialisable dict of tracked field values for this lead.
        Called before and after write() to capture old/new data.
        """
        self.ensure_one()
        snapshot = {}
        for fname in AUDIT_TRACKED_FIELDS:
            val = self[fname]
            if hasattr(val, 'id'):
                # Many2one → store as (id, name)
                snapshot[fname] = (val.id, val.display_name) if val else False
            elif isinstance(val, models.BaseModel):
                snapshot[fname] = val.ids
            else:
                snapshot[fname] = val
        return snapshot

    def write(self, vals):
        """
        Override write() to capture AuditHistory before and after the change.
        Only snapshots when tracked fields are modified.
        """
        # Determine which tracked fields are being changed
        changed = set(vals.keys()) & set(AUDIT_TRACKED_FIELDS)

        old_snapshots = {}
        if changed:
            for rec in self:
                old_snapshots[rec.id] = rec._get_audit_snapshot()

        result = super().write(vals)

        if changed:
            AuditHistory = self.env['beto.audit.history']
            for rec in self:
                if rec.id in old_snapshots:
                    new_snap = rec._get_audit_snapshot()
                    old_snap = old_snapshots[rec.id]
                    # Only record if something actually changed
                    if old_snap != new_snap:
                        AuditHistory.sudo().create({
                            'res_model': 'crm.lead',
                            'res_id': rec.id,
                            'res_name': rec.name,
                            'changed_fields': ', '.join(sorted(changed)),
                            'old_data': json.dumps(old_snap, default=str),
                            'new_data': json.dumps(new_snap, default=str),
                        })

        return result

    # ── Soft-delete override ──────────────────────────────────────────────────

    def unlink(self):
        """
        Prevent hard-delete of LeadMaster leads.
        Archive (soft-delete) instead.
        """
        lead_pipeline = self.filtered('x_is_lead_pipeline')
        if lead_pipeline:
            _logger.warning(
                "beto_crm: Archiving %d LeadMaster lead(s) instead of hard-delete: %s",
                len(lead_pipeline),
                lead_pipeline.mapped('name'),
            )
            lead_pipeline.write({'active': False})
            return True
        return super().unlink()

    # ── Convenience action (open form as dialog) ──────────────────────────────

    def action_open_edit_form(self):
        """Open this lead in the LeadMaster Edit Lead dialog."""
        return {
            'name': 'Edit Lead',
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'res_id': self.id,
            'view_mode': 'form',
            'view_id': self.env.ref('beto_crm.view_beto_crm_lead_form').id,
            'target': 'new',
            'context': {'dialog_size': 'medium', 'beto_crm_dialog': True},
        }

    def action_create_and_close(self):
        """Called by 'Create Lead' footer button — saves and closes dialog."""
        return {'type': 'ir.actions.act_window_close'}

    def action_save_and_close(self):
        """Called by 'Save' footer button on edit — saves and closes dialog."""
        return {'type': 'ir.actions.act_window_close'}

    def action_convert_to_opportunity_beto(self):
        """Open the official Odoo 19 Lead-to-Opportunity conversion wizard."""
        self.ensure_one()
        # Find the standard action for lead conversion
        action = self.env.ref('crm.action_crm_lead2opportunity_partner').read()[0]
        # Ensure the lead remains in the LeadMaster pipeline after conversion
        action['context'] = dict(self.env.context, 
                                 default_lead_id=self.id,
                                 default_x_is_lead_pipeline=True)
        return action
