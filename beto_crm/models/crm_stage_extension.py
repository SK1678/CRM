from odoo import models, fields


class CrmStageExtension(models.Model):
    """
    Extend crm.stage to tag stages that belong to the LeadMaster pipeline.
    Minimum change: one Boolean flag added via inheritance.
    """
    _inherit = 'crm.stage'

    x_is_lead_pipeline = fields.Boolean(
        string='Is LeadMaster Stage',
        default=False,
        help="If enabled, this stage appears in the LeadMaster CRM pipeline view.",
    )
