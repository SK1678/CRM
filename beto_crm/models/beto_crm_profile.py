from odoo import models, fields


class BetoCrmProfile(models.Model):
    """
    Lightweight lookup table for Freelance Platform Profile Names.
    e.g. App_Oreo, Fiverr_Main, Upwork_Dev
    Used as Many2one on crm.lead (x_profile_id).
    """
    _name = 'beto.crm.profile'
    _description = 'LeadMaster Profile'
    _order = 'name'

    name = fields.Char(string='Profile Name', required=True, index=True)
    active = fields.Boolean(default=True)  # soft-delete support
    color = fields.Integer(string="Color Index")

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'Profile Name must be unique.'),
    ]

    def unlink(self):
        self.env['ir.model.data'].sudo().search([
            ('model', '=', self._name),
            ('res_id', 'in', self.ids)
        ]).unlink()
        return super().unlink()
