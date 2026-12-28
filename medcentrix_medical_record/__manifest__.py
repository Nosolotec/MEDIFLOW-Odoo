{
    "name": "MedCentrix Medical Record",
    "version": "18.0.1.4.0",
    "summary": "Campos adicionales de la ficha del paciente y de la cita médica",
    "category": "Medical",
    "author": "Nosolotec",
    "license": "LGPL-3",
    "depends": [
        "mediflow",
        # Pestaña «Información personal» del contacto (OCA partner-contact)
        "partner_contact_personal_information_page",
        # Datos personales del contacto que se sincronizan con la ficha
        "partner_contact_gender",
        "partner_contact_birthdate",
        "partner_contact_nationality",
        # Estado civil del contacto (localización Ecuador de Elipsys)
        "elipsys_l10n_ec_base",
        # Provincias, cantones y parroquias de Ecuador
        "base_address_extended",
        "elipsys_l10n_ec_ote",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/mediflow_family_disease_data.xml",
        "data/mediflow_exam_item_data.xml",
        "views/mediflow_catalog_views.xml",
        "views/mediflow_patient_views.xml",
        "views/res_partner_views.xml",
        "views/mediflow_encounter_views.xml",
        "views/mediflow_problem_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
