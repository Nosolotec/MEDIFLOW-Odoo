# -*- coding: utf-8 -*-
from odoo import fields, models


class MediflowPractitioner(models.Model):
    _inherit = "mediflow.practitioner"

    acess_registry = fields.Char(
        string="Registro ACESS",
        help="Registro profesional ACESS del prescriptor, obligatorio "
             "en la receta médica según el A.M. 00031-2020.",
    )

    mobile = fields.Char(
        string="Teléfono de contacto",
        compute="_compute_mobile",
        help="Se toma del contacto del prescriptor (celular, o teléfono si no hay celular).",
    )

    def _compute_mobile(self):
        for rec in self:
            partner = rec.partner_id
            rec.mobile = (partner.mobile or partner.phone or "") if partner else ""