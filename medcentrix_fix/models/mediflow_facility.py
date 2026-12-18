# -*- coding: utf-8 -*-
from odoo import api, fields, models


class MediflowFacility(models.Model):
    """Establecimiento médico: catálogo informativo (nombre y código).

    Se elige en las citas y se imprime en la receta como "Establecimiento de salud".
    """

    _name = "mediflow.facility"
    _description = "Medical Establishment"
    _order = "name"

    name = fields.Char(string="Name", required=True)
    code = fields.Char(
        string="Code",
        help="Medical establishment code (informative).",
    )
    active = fields.Boolean(default=True)

    @api.model
    def _default_facility(self):
        """Si solo existe un establecimiento activo, las citas lo traen por defecto."""
        facilities = self.search([], limit=2)
        return facilities if len(facilities) == 1 else self.browse()
