from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime

class MaintenanceRequest(models.Model):
    _name = 'real_estate.maintenance'
    _description = 'Property Maintenance Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, date_requested desc'

    name = fields.Char(string='Reference', required=True, readonly=True, default='New')
    property_id = fields.Many2one('real_estate.property', string='Property', required=True, 
                                domain="[('status', '!=', 'sold')]")
    tenant_id = fields.Many2one('real_estate.tenant', string='Reported By', 
                              domain="[('property_id', '=', property_id)]")
    
    # Maintenance Details
    category_id = fields.Many2one('real_estate.maintenance.category', string='Category', required=True)
    description = fields.Html(string='Issue Description', required=True)
    priority = fields.Selection([
        ('0', 'Low'),
        ('1', 'Normal'),
        ('2', 'High'),
        ('3', 'Emergency')
    ], string='Priority', default='1', tracking=True)
    
    # Scheduling
    date_requested = fields.Datetime(string='Requested On', default=fields.Datetime.now, readonly=True)
    date_scheduled = fields.Datetime(string='Scheduled For')
    date_completed = fields.Datetime(string='Completed On', readonly=True)
    
    # Assignment
    assigned_to = fields.Many2one('res.users', string='Assigned To', 
                                 default=lambda self: self.env.user,
                                 domain=[('share', '=', False)])
    vendor_id = fields.Many2one('res.partner', string='Vendor', 
                              domain="[('supplier_rank', '>', 0)]")
    
    # Status
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('waiting_parts', 'Waiting for Parts'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # Costing
    estimated_cost = fields.Float(string='Estimated Cost')
    actual_cost = fields.Float(string='Actual Cost')
    currency_id = fields.Many2one('res.currency', string='Currency', 
                                default=lambda self: self.env.company.currency_id)
    
    # Related Fields
    property_owner_id = fields.Many2one(related='property_id.owner_id', string='Property Owner', 
                                      store=True, readonly=True)
    property_agent_id = fields.Many2one(related='property_id.agent_id', string='Property Agent', 
                                      store=True, readonly=True)
    
    # Image Attachments
    before_image = fields.Binary(string='Before Image')
    after_image = fields.Binary(string='After Image')
    
    # Computed fields
    duration = fields.Float(string='Duration (hours)', compute='_compute_duration', store=True)
    is_overdue = fields.Boolean(string='Is Overdue', compute='_compute_overdue')
    
    _sql_constraints = [
        ('check_dates', 'CHECK(date_completed >= date_requested)', 
         'Completion date must be after the request date!'),
    ]
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('real_estate.maintenance') or 'New'
        return super().create(vals_list)
    
    @api.depends('date_requested', 'date_completed')
    def _compute_duration(self):
        for record in self:
            if record.date_requested and record.date_completed:
                delta = record.date_completed - record.date_requested
                record.duration = delta.total_seconds() / 3600  # Convert to hours
            else:
                record.duration = 0.0
    
    def _compute_overdue(self):
        for record in self:
            if record.state in ['confirmed', 'in_progress', 'waiting_parts'] and record.date_scheduled:
                record.is_overdue = fields.Datetime.now() > record.date_scheduled
            else:
                record.is_overdue = False
    
    @api.constrains('date_scheduled')
    def _check_scheduled_date(self):
        for record in self:
            if record.date_scheduled and record.date_scheduled < fields.Datetime.now():
                raise ValidationError("Scheduled date cannot be in the past!")
    
    def action_confirm(self):
        self.write({'state': 'confirmed'})
        self.property_id.status = 'maintenance'
    
    def action_start(self):
        self.write({'state': 'in_progress'})
    
    def action_waiting_parts(self):
        self.write({'state': 'waiting_parts'})
    
    def action_complete(self):
        self.write({
            'state': 'completed',
            'date_completed': fields.Datetime.now()
        })
        self.property_id.status = 'available'
        
        # Notify tenant if maintenance is completed
        if self.tenant_id and self.tenant_id.email:
            template = self.env.ref('real_estate_management.email_template_maintenance_complete', False)
            if template:
                template.send_mail(self.id, force_send=True)
    
    def action_cancel(self):
        self.write({'state': 'cancelled'})
        if self.property_id.status == 'maintenance':
            self.property_id.status = 'available'
    
    def action_reset_to_draft(self):
        self.write({'state': 'draft'})
    
    def create_vendor_bill(self):
        self.ensure_one()
        if not self.vendor_id:
            raise UserError(_("Please select a vendor first."))
        
        return {
            'name': _('Create Bill'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'context': {
                'default_move_type': 'in_invoice',
                'default_partner_id': self.vendor_id.id,
                'default_invoice_line_ids': [(0, 0, {
                    'name': f'Maintenance - {self.name}: {self.category_id.name}',
                    'quantity': 1,
                    'price_unit': self.actual_cost or self.estimated_cost or 0,
                })]
            },
            'target': 'current',
        }


class MaintenanceCategory(models.Model):
    _name = 'real_estate.maintenance.category'
    _description = 'Maintenance Category'
    _order = 'name'
    
    name = fields.Char(string='Category', required=True, translate=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)
    
    _sql_constraints = [
        ('name_uniq', 'unique (name)', 'Category name already exists!'),
    ]
