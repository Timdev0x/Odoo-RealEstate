{
    'name': 'Real Estate Management',
    'version': '1.0',
    'summary': 'Manage real estate properties, tenants, and maintenance',
    'description': """
        Real Estate Management Module
        ===========================
        This module helps manage real estate properties, tenants, leases, and maintenance requests.
        Features:
        - Property management with images and details
        - Tenant and lease management
        - Maintenance request tracking
        - Document management
        - Financial tracking
    """,
    'author': 'Timothy Mathenge',
    'website': 'https://www.yourwebsite.com',
    'category': 'Real Estate',
    'depends': ['base', 'mail', 'account', 'maintenance'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/property_views.xml',
        'views/tenant_views.xml',
        'views/maintenance_views.xml',
        'views/menus.xml',
    ],
    'demo': [
        'demo/property_demo.xml',
        'demo/tenant_demo.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
