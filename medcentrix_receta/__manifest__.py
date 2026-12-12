{
    "name": "MedCentrix - Receta médica (A.M. 00031-2020)",
    "version": "18.0.1.0.0",
    "summary": "Receta médica e indicaciones desprendibles conforme al Acuerdo Ministerial 00031-2020 del MSP Ecuador",
    "category": "Medical",
    "author": "Deming Solutions",
    "license": "LGPL-3",
    # Cambie 'mediflow' por el nombre técnico (carpeta) de su módulo MedCentrix si es distinto
    "depends": ["mediflow", "portal"],
    "data": [
        "views/practitioner_views.xml",
        "report/paperformat.xml",
        "report/receta_report.xml",
        "views/prescription_views.xml",
        "views/menu_views.xml",
        "views/portal_templates.xml",
    ],
    "installable": True,
    "application": False,
}
