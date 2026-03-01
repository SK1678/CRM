from odoo import models, fields


class BetoAuditHistory(models.Model):
    """
    Immutable audit log for crm.lead field changes.

    Each row is a snapshot pair: old_data (before write) + new_data (after write).
    Created automatically by CrmLeadExtension.write() override.
    Never updated or deleted — this is an append-only audit trail.
    """
    _name = 'beto.audit.history'
    _description = 'LeadMaster Audit History'
    _order = 'create_date desc'
    _rec_name = 'res_name'
    _log_access = True   # keep create_date, write_date, create_uid

    # ── Fields ────────────────────────────────────────────────────────────────

    res_model = fields.Char(
        string='Model',
        readonly=True,
        required=True,
        default='crm.lead',
        index=True,
    )

    res_id = fields.Integer(
        string='Record ID',
        readonly=True,
        required=True,
        index=True,
    )

    res_name = fields.Char(
        string='Record Name',
        readonly=True,
        help='Display name of the modified record at the time of change.',
    )

    changed_fields = fields.Char(
        string='Changed Fields',
        readonly=True,
        help='Comma-separated list of field names that were modified.',
    )

    old_data = fields.Text(
        string='Old Data (JSON)',
        readonly=True,
        help='JSON snapshot of tracked field values BEFORE the change.',
    )

    new_data = fields.Text(
        string='New Data (JSON)',
        readonly=True,
        help='JSON snapshot of tracked field values AFTER the change.',
    )

    # ── Computed: human-readable diff ────────────────────────────────────────

    diff_summary = fields.Char(
        string='Summary',
        compute='_compute_diff_summary',
        store=False,
    )

    diff_flow_html = fields.Html(
        string='Visual Data Flow',
        compute='_compute_diff_summary',
        store=False,
    )

    def _compute_diff_summary(self):
        import json
        for rec in self:
            try:
                old = json.loads(rec.old_data or '{}')
                new = json.loads(rec.new_data or '{}')
                parts = []
                html_parts = []
                
                for k in (rec.changed_fields or '').split(', '):
                    k = k.strip()
                    if k and old.get(k) != new.get(k):
                        old_val = old.get(k)
                        new_val = new.get(k)
                        
                        # Handle tuples from many2one (e.g., [25, 'Message Sent'] -> 'Message Sent')
                        def extract_val(v):
                            if isinstance(v, (list, tuple)) and len(v) == 2:
                                return str(v[1])
                            return str(v)
                            
                        old_s = extract_val(old_val)
                        new_s = extract_val(new_val)

                        parts.append(f"{k}: {old_val!r} → {new_val!r}")
                        
                        html_parts.append(f"""
                            <div class="d-inline-flex align-items-center bg-light border border-secondary border-opacity-25 rounded px-2 py-1 me-2 mb-1" style="font-size: 12px; white-space: nowrap;">
                                <span class="fw-bold text-dark me-2 border-end pe-2"><i class="fa fa-pencil text-muted me-1"></i>{k}</span>
                                <span class="text-danger me-1"><del>{old_s}</del></span>
                                <i class="fa fa-long-arrow-right text-muted mx-1"></i>
                                <span class="text-success fw-bold ms-1">{new_s}</span>
                            </div>
                        """)
                        
                rec.diff_summary = ' | '.join(parts) if parts else '(no diff)'
                
                if html_parts:
                    rec.diff_flow_html = f'<div class="d-flex flex-wrap">{"".join(html_parts)}</div>'
                else:
                    rec.diff_flow_html = '<div class="alert alert-info">No visual changes to display.</div>'
                    
            except Exception as e:
                rec.diff_summary = '(parse error)'
                rec.diff_flow_html = f'<div class="alert alert-danger">Error rendering visual flow: {str(e)}</div>'

    # ── Prevent modification ──────────────────────────────────────────────────

    def write(self, vals):
        raise models.ValidationError(
            "Audit history records are immutable and cannot be modified."
        )

    def unlink(self):
        raise models.ValidationError(
            "Audit history records cannot be deleted. "
            "This is a permanent audit trail."
        )
