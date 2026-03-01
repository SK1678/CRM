from odoo import models, fields

class BetoCrmStatus(models.Model):
    _name = 'beto.crm.status'
    _description = 'CRM Status'

    name = fields.Char(string='Status', required=True)
    color = fields.Integer(string='Color Index')
    x_is_lead_pipeline = fields.Boolean(
        string='Is Pipeline Status',
        help='If checked, this status is meant for active Leads/Opportunities, not Incoming Queries.',
        default=False
    )

    def unlink(self):
        self.env['ir.model.data'].sudo().search([
            ('model', '=', self._name),
            ('res_id', 'in', self.ids)
        ]).unlink()
        return super().unlink()

class BetoCrmProjectCategory(models.Model):
    _name = 'beto.crm.project.category'
    _description = 'Project Category'

    name = fields.Char(string='Category', required=True)
    color = fields.Integer(string='Color Index')

    def unlink(self):
        self.env['ir.model.data'].sudo().search([
            ('model', '=', self._name),
            ('res_id', 'in', self.ids)
        ]).unlink()
        return super().unlink()


class BetoCrmCondition(models.Model):
    _name = 'beto.crm.condition'
    _description = 'CRM Condition'

    name = fields.Char(string='Condition', required=True)
    color = fields.Integer(string='Color Index')

    def unlink(self):
        self.env['ir.model.data'].sudo().search([
            ('model', '=', self._name),
            ('res_id', 'in', self.ids)
        ]).unlink()
        return super().unlink()
