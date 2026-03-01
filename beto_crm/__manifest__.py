{
    'name': 'Beto CRM — LeadMaster',
    'version': '19.0.1.0.0',
    'summary': 'Minimal-change CRM built on crm.lead with Figma-spec UI, audit history, and incoming query pipeline.',
    'category': 'CRM',
    'author': 'Betopia',
    'depends': ['crm', 'sale_crm'],
    'data': [
        # Security
        'security/beto_crm_groups.xml',
        'security/ir.model.access.csv',
        # Seed data
        'data/crm_stage_data.xml',
        'data/beto_crm_profile_data.xml',
        'data/beto_lists_data.xml',
        # Views — new models
        'views/beto_crm_profile_views.xml',
        'views/beto_incoming_query_views.xml',
        'views/beto_audit_history_views.xml',
        'views/beto_lists_views.xml',
        # Views — crm.lead extensions
        'views/crm_lead_views.xml',
        'views/beto_crm_actions.xml',
        'views/beto_crm_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'beto_crm/static/src/scss/beto_crm.scss',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
