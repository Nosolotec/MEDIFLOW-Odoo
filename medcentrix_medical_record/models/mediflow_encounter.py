from odoo import api, fields, models

# Los hallazgos los ven y editan los mismos roles que los signos vitales.
FINDING_GROUPS = "mediflow.group_mediflow_nurse,mediflow.group_mediflow_compliance"


class MediflowEncounter(models.Model):
    _inherit = "mediflow.encounter"

    ros_finding_ids = fields.One2many(
        "mediflow.exam.finding", "encounter_id", string="Review of Systems",
        domain=[("section", "=", "ros")], groups=FINDING_GROUPS)
    physical_finding_ids = fields.One2many(
        "mediflow.exam.finding", "encounter_id", string="Regional Physical Exam",
        domain=[("section", "=", "physical")], groups=FINDING_GROUPS)

    @api.model_create_multi
    def create(self, vals_list):
        encounters = super().create(vals_list)
        encounters._load_exam_items()
        return encounters

    def _load_exam_items(self):
        """Agrega a la cita los ítems activos del catálogo que no tenga."""
        # Las filas las genera el sistema: se crean aunque quien registra la
        # cita (por ejemplo, recepción) no tenga acceso a los hallazgos.
        items = self.env["mediflow.exam.item"].sudo().search([])
        Finding = self.env["mediflow.exam.finding"].sudo()
        for encounter in self:
            existing = Finding.search(
                [("encounter_id", "=", encounter.id)]).item_id
            missing = items - existing
            if missing:
                Finding.create([
                    {"encounter_id": encounter.id, "item_id": item.id}
                    for item in missing
                ])

    def action_load_exam_items(self):
        """Botón «Cargar ítems»: para citas creadas antes del módulo o
        cuando se agregan ítems nuevos al catálogo."""
        self.check_access("write")
        self._load_exam_items()
        return True
