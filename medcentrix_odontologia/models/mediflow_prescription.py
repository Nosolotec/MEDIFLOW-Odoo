# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MediflowPrescription(models.Model):
    """Receta emitida desde una cita odontológica.

    Reutiliza la receta de MediFlow y el reporte/portal de medcentrix_receta
    (A.M. 00031-2020), sin peso, con título dental y diagnóstico tomado de la cita.
    """

    _inherit = "mediflow.prescription"

    # La receta de MediFlow se enlaza a la cita médica; aquí se enlaza a la visita
    dental_visit_id = fields.Many2one(
        "aerya.dental.visit",
        string="Dental Appointment",
        index=True,
        copy=False,
        ondelete="set null",
    )

    @api.depends(
        "encounter_id.problem_ids.icd_code",
        "encounter_id.problem_ids.name",
        "dental_visit_id.reason",
        "dental_visit_id.finding_ids.tooth",
        "dental_visit_id.finding_ids.type_id",
    )
    def _compute_diagnosis(self):
        """En recetas dentales el diagnóstico sale de la cita: las condiciones
        registradas en el odontograma (p. ej. 'Caries 16'); si no hay, el motivo."""
        super()._compute_diagnosis()
        for rx in self.filtered("dental_visit_id"):
            visit = rx.dental_visit_id.sudo()
            conditions = visit.finding_ids.filtered(lambda f: f.type_id.kind == "condition")
            parts = ["%s %s" % (f.type_id.name, f.tooth) for f in conditions]
            rx.diagnosis = "; ".join(parts) or visit.reason or False

    def _get_establishment(self, company):
        """En recetas dentales se imprime el establecimiento de la cita odontológica."""
        visit = self.dental_visit_id.sudo()
        if visit.facility_id:
            return visit.facility_id.name
        return super()._get_establishment(company)

    def get_receta_report_data(self):
        """Agrega a los datos de la receta los de la cita odontológica."""
        data = super().get_receta_report_data()
        visit = self.dental_visit_id.sudo()
        data.update(
            {
                "is_dental": bool(visit),
            }
        )
        if visit:
            # El peso no aplica a una receta odontológica
            data["weight"] = ""
        return data
