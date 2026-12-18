{
    "name": "MedCentrix - Fix",
    "version": "18.0.1.0.0",
    "summary": "Mejoras y ajustes sobre MediFlow que no pertenecen a un módulo clínico concreto",
    "category": "Medical",
    "author": "Deming Solutions",
    "license": "LGPL-3",
    "depends": ["mediflow"],
    "data": [
        "security/ir.model.access.csv",
        "views/facility_views.xml",
        "views/appointment_views.xml",
        "views/encounter_views.xml",
    ],
    "installable": True,
    "application": False,
}
