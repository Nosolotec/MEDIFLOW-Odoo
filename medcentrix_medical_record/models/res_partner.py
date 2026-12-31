from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Se guarda en el propio contacto de emergencia (el contacto que se crea
    # desde la ficha del paciente). La dirección es el campo estándar «street».
    emergency_relationship = fields.Char(string="Relationship")
    # Contactos de emergencia de las fichas vinculadas a este contacto.
    # No se guarda: se muestra en el contacto principal del paciente.
    mediflow_emergency_contact_ids = fields.Many2many(
        "res.partner",
        relation="medcentrix_partner_emergency_contact_rel",
        column1="partner_id",
        column2="emergency_contact_id",
        string="Emergency Contacts",
        compute="_compute_mediflow_emergency_contact_ids",
        groups="mediflow.group_mediflow_nurse",
    )

    @api.depends("mediflow_patient_ids.emergency_contact_ids")
    def _compute_mediflow_emergency_contact_ids(self):
        for partner in self:
            partner.mediflow_emergency_contact_ids = \
                partner.mediflow_patient_ids.emergency_contact_ids

    def write(self, vals):
        res = super().write(vals)
        # Contacto → ficha: el género y la fecha de nacimiento se guardan en
        # las dos partes (mediflow los usa en la ficha), así que se copian a
        # las fichas vinculadas. Un valor vacío no borra el de la ficha.
        if not self.env.context.get("mediflow_no_sync") \
                and ({"gender", "birthdate_date"} & set(vals)):
            self._push_gender_birthdate_to_patients()
        return res

    def _push_gender_birthdate_to_patients(self):
        for partner in self.sudo():
            if partner.is_company:
                continue
            patient_vals = {}
            if partner.gender:
                patient_vals["gender"] = partner.gender
            if partner.birthdate_date:
                patient_vals["birthdate"] = partner.birthdate_date
            if not patient_vals:
                continue
            for patient in partner.with_context(active_test=False).mediflow_patient_ids:
                # Las fichas fallecidas o fusionadas no se pueden modificar
                if patient.state in patient._sm_terminal:
                    continue
                changes = {key: value for key, value in patient_vals.items()
                           if patient[key] != value}
                if changes:
                    patient.with_context(mediflow_no_sync=True).write(changes)
