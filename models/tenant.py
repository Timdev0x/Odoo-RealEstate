from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, datetime, timedelta

class Tenant(models.Model):
    _name = 'real_estate.tenant'
    _description = 'Property Tenant'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Tenant Name', required=True, tracking=True)
    partner_id = fields.Many2one('res.partner', string='Related Contact', required=True, 
                               domain=[('is_company', '=', False)])
    email = fields.Char(related='partner_id.email', string='Email', readonly=False)
    phone = fields.Char(related='partner_id.phone', string='Phone', readonly=False)
    mobile = fields.Char(related='partner_id.mobile', string='Mobile', readonly=False)
    
    property_id = fields.Many2one('real_estate.property', string='Rented Property', 
                                domain="[('status', 'in', ['available', 'rented'])]")
    
    # Lease Information
    lease_start_date = fields.Date(string='Lease Start Date', default=fields.Date.today())
    lease_end_date = fields.Date(string='Lease End Date', 
                               default=lambda self: fields.Date.add(fields.Date.today(), years=1))
    lease_duration = fields.Integer(string='Lease Duration (months)', compute='_compute_lease_duration', 
                                  store=True)
    monthly_rent = fields.Monetary(string='Monthly Rent', currency_field='currency_id')
    security_deposit = fields.Monetary(string='Security Deposit', currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string='Currency', 
                                default=lambda self: self.env.company.currency_id)
    
    # Emergency Contact
    emergency_contact = fields.Char(string='Emergency Contact')
    emergency_phone = fields.Char(string='Emergency Phone')
    
    # Status
    active = fields.Boolean(string='Active', default=True)
    lease_status = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('terminated', 'Terminated')
    ], string='Lease Status', default='draft', tracking=True)
    
    # Documents
    id_proof = fields.Binary(string='ID Proof')
    id_proof_filename = fields.Char('ID Proof Filename')
    contract_document = fields.Binary(string='Lease Agreement')
    contract_document_filename = fields.Char('Lease Agreement Filename')
    
    # Payment Information
    payment_term_id = fields.Many2one('account.payment.term', string='Payment Terms')
    payment_journal_id = fields.Many2one('account.journal', string='Payment Journal', 
                                       domain=[('type', 'in', ['bank', 'cash'])])
    
    # Computed fields
    days_remaining = fields.Integer(string='Days Remaining', compute='_compute_days_remaining')
    is_lease_expired = fields.Boolean(string='Lease Expired', compute='_compute_days_remaining')
    
    _sql_constraints = [
        ('check_lease_dates', 'CHECK(lease_end_date >= lease_start_date)', 
         'Lease end date must be after the start date!'),
    ]
    
    @api.depends('lease_start_date', 'lease_end_date')
    def _compute_lease_duration(self):
        for record in self:
            if record.lease_start_date and record.lease_end_date:
                delta = (record.lease_end_date - record.lease_start_date).days
                record.lease_duration = round(delta / 30)  # Approximate months
            else:
                record.lease_duration = 0
    
    @api.depends('lease_end_date', 'lease_status')
    def _compute_days_remaining(self):
        today = fields.Date.today()
        for record in self:
            if record.lease_end_date and record.lease_status == 'active':
                delta = (record.lease_end_date - today).days
                record.days_remaining = delta if delta > 0 else 0
                record.is_lease_expired = delta < 0
            else:
                record.days_remaining = 0
                record.is_lease_expired = False
    
    @api.constrains('lease_start_date', 'lease_end_date')
    def _check_lease_dates(self):
        for record in self:
            if record.lease_start_date and record.lease_end_date:
                if record.lease_end_date < record.lease_start_date:
                    raise ValidationError(_('Lease end date cannot be before the start date.'))
                if record.lease_start_date < date.today() and record.lease_status == 'draft':
                    raise ValidationError(_('Cannot create a lease in the past with draft status.'))
    
    def action_activate_lease(self):
        self.ensure_one()
        if not self.property_id:
            raise ValidationError(_('Please select a property for this lease.'))
        if self.property_id.status == 'rented':
            raise ValidationError(_('This property is already rented to another tenant.'))
            
        self.lease_status = 'active'
        self.property_id.status = 'rented'
        
        # Create a new invoice for the security deposit
        if self.security_deposit > 0:
            self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': self.partner_id.id,
                'invoice_date': fields.Date.today(),
                'invoice_line_ids': [(0, 0, {
                    'name': f'Security Deposit - {self.property_id.name}',
                    'quantity': 1,
                    'price_unit': self.security_deposit,
                })]
            })
    
    def action_terminate_lease(self):
        self.ensure_one()
        self.lease_status = 'terminated'
        if self.property_id:
            self.property_id.status = 'available'
    
    def action_renew_lease(self, new_end_date):
        self.ensure_one()
        if new_end_date <= self.lease_end_date:
            raise ValidationError(_('New end date must be after the current end date.'))
        self.lease_end_date = new_end_date
    
    def send_lease_reminder(self):
        """Send lease expiration reminder to tenant"""
        template = self.env.ref('real_estate_management.email_template_lease_reminder', False)
        if template and self.lease_status == 'active' and not self.is_lease_expired:
            template.send_mail(self.id, force_send=True)
    
    def _cron_check_lease_expiry(self):
        """Cron job to check for expiring leases and send reminders"""
        expiring_soon = self.search([
            ('lease_status', '=', 'active'),
            ('lease_end_date', '<=', fields.Date.add(fields.Date.today(), days=30)),
            ('lease_end_date', '>=', fields.Date.today())
        ])
        
        for tenant in expiring_soon:
            tenant.send_lease_reminder()
        
        # Mark expired leases
        expired_leases = self.search([
            ('lease_status', '=', 'active'),
            ('lease_end_date', '<', fields.Date.today())
        ])
        expired_leases.write({'lease_status': 'expired'})
        expired_leases.mapped('property_id').write({'status': 'available'})
