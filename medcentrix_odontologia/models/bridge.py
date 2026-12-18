# -*- coding: utf-8 -*-
"""Utilidades comunes del puente entre MediFlow y Aerya."""
from odoo.exceptions import UserError

# Solo se ofrecen profesionales odontológicos
PRACTITIONER_DOMAIN = "[('is_dental', '=', True)]"


def bridge_vals(env, vals):
    """Devuelve los valores de Aerya (patient_id, dentist_id) calculados a partir
    del paciente y el profesional de MediFlow.

    - El paciente de MediFlow aporta su contacto (res.partner).
    - El login del profesional es opcional (igual que en MediFlow): si lo tiene se
      usa como usuario de Aerya; si no, Aerya conserva su valor por defecto (el
      usuario que registra).
    """
    vals = dict(vals)
    if vals.get("mediflow_patient_id"):
        patient = env["mediflow.patient"].browse(vals["mediflow_patient_id"])
        if not patient.partner_id:
            raise UserError(
                env._(
                    "The patient %s has no contact. Open the patient and save it first.",
                    patient.display_name,
                )
            )
        vals["patient_id"] = patient.partner_id.id
    if vals.get("practitioner_id"):
        practitioner = env["mediflow.practitioner"].browse(vals["practitioner_id"])
        if practitioner.user_id:
            vals["dentist_id"] = practitioner.user_id.id
    return vals
