from odoo import models, fields, api
from odoo.exceptions import ValidationError

class Property(models.Model):
    _name = 'real_estate.property'
    _description = 'Real Estate Property'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string='Property Name', required=True, tracking=True)
    property_type = fields.Selection([
        ('house', 'House'),
        ('apartment', 'Apartment'),
        ('office', 'Office'),
        ('land', 'Land')
    ], string='Type', required=True, default='house', tracking=True)
    
    description = fields.Text(string='Description')
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street2')
    city = fields.Char(string='City')
    state_id = fields.Many2one('res.country.state', string='State')
    zip = fields.Char(string='ZIP')
    country_id = fields.Many2one('res.country', string='Country')
    
    bedrooms = fields.Integer(string='Bedrooms')
    bathrooms = fields.Integer(string='Bathrooms')
    area = fields.Float(string='Area (sqm)')
    price = fields.Monetary(string='Price', currency_field='currency_id')
    currency_id = fields.Many2one('res.currency', string='Currency', 
                                default=lambda self: self.env.company.currency_id)
    
    status = fields.Selection([
        ('available', 'Available'),
        ('rented', 'Rented'),
        ('sold', 'Sold'),
        ('maintenance', 'Under Maintenance')
    ], string='Status', default='available', tracking=True)
    
    owner_id = fields.Many2one('res.partner', string='Owner', required=True)
    agent_id = fields.Many2one('res.users', string='Agent', 
                             default=lambda self: self.env.user)
    
    image = fields.Binary(string='Image', attachment=True)
    image_medium = fields.Binary(string='Medium Image', attachment=True)
    image_small = fields.Binary(string='Small Image', attachment=True)
    
    active = fields.Boolean(string='Active', default=True)
    date_availability = fields.Date(string='Available From', 
                                  default=fields.Date.add(fields.Date.today(), months=1))
    
    # Computed fields
    full_address = fields.Char(string='Full Address', compute='_compute_full_address', store=True)
    
    # Relational fields
    tenant_ids = fields.One2many('real_estate.tenant', 'property_id', string='Tenants')
    maintenance_ids = fields.One2many('real_estate.maintenance', 'property_id', 
                                    string='Maintenance Requests')
    
    _sql_constraints = [
        ('check_price', 'CHECK(price >= 0)', 'The property price must be positive.'),
    ]
    
    @api.depends('street', 'street2', 'city', 'state_id', 'zip', 'country_id')
    def _compute_full_address(self):
        for record in self:
            address_parts = []
            if record.street:
                address_parts.append(record.street)
            if record.street2:
                address_parts.append(record.street2)
            if record.city:
                address_parts.append(record.city)
            if record.state_id:
                address_parts.append(record.state_id.name)
            if record.zip:
                address_parts.append(record.zip)
            if record.country_id:
                address_parts.append(record.country_id.name)
            record.full_address = ', '.join(address_parts)
    
    @api.constrains('date_availability')
    def _check_availability_date(self):
        for record in self:
            if record.date_availability and record.date_availability < fields.Date.today():
                raise ValidationError("The availability date cannot be in the past.")
    
    def action_set_available(self):
        self.ensure_one()
        self.status = 'available'
    
    def action_set_rented(self):
        self.ensure_one()
        self.status = 'rented'
    
    def action_set_sold(self):
        self.ensure_one()
        self.status = 'sold'
    
    def action_set_maintenance(self):
        self.ensure_one()
        self.status = 'maintenance'
