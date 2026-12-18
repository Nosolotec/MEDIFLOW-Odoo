# -*- coding: utf-8 -*-
from odoo import fields, models


class DentalProcedure(models.Model):
    """Tratamiento del catálogo de Aerya, enlazado al catálogo de servicios de
    MediFlow (charge master) para facturar por el flujo de MediFlow."""

    _inherit = "aerya.dental.procedure"

    # El producto del tratamiento debe ser un servicio (solo afecta al selector)
    product_id = fields.Many2one(
        domain="[('sale_ok', '=', True), ('type', '=', 'service')]",
    )
    charge_master_id = fields.Many2one(
        "mediflow.charge.master",
        string="Billing Service",
        readonly=True,
        copy=False,
        ondelete="set null",
        help="Service of the MediFlow catalog used to bill this treatment. "
        "It is created automatically the first time the treatment is billed.",
    )

    def _get_charge_master(self):
        """Devuelve el servicio de MediFlow de este tratamiento; lo crea si falta
        (categoría Procedure, con el producto del tratamiento)."""
        self.ensure_one()
        master = self.charge_master_id
        if not master:
            Master = self.env["mediflow.charge.master"].sudo()
            code = "DENT-%s" % (self.code or self.id)
            # El código es único por compañía: si ya existe, se añade el id
            if Master.search_count(
                [("code", "=", code), ("company_id", "=", self.company_id.id)]
            ):
                code = "%s-%s" % (code, self.id)
            master = Master.create(
                {
                    "name": self.name,
                    "code": code,
                    "category": "procedure",
                    "price": self.product_id.lst_price,
                    "product_id": self.product_id.id,
                    "company_id": self.company_id.id,
                }
            )
            self.sudo().charge_master_id = master
        return master
