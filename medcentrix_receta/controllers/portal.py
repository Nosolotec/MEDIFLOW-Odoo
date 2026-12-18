# -*- coding: utf-8 -*-
from odoo import http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

REPORT_REF = "medcentrix_receta.action_report_receta"


class RecetaPortal(CustomerPortal):
    """Página de la receta, con el diseño del portal de Odoo (igual que la factura)."""

    # Contador de la tarjeta «Recetas» en /my (igual que la de facturas).
    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "receta_count" in counters:
            Rx = request.env["mediflow.prescription"]
            values["receta_count"] = (
                Rx.search_count([], limit=1) if Rx.has_access("read") else 0
            )
        return values

    # Lista de recetas: destino del enlace «Recetas» en las migas de pan.
    @http.route(["/my/recetas", "/my/recetas/page/<int:page>"],
                type="http", auth="user", website=True)
    def portal_my_recetas(self, page=1, **kw):
        Rx = request.env["mediflow.prescription"]
        try:
            total = Rx.search_count([])
        except AccessError:
            return request.redirect("/my")
        pager = portal_pager(url="/my/recetas", total=total, page=page,
                             step=self._items_per_page)
        recetas = Rx.search([], order="prescribed_date desc, id desc",
                            limit=self._items_per_page, offset=pager["offset"])
        return request.render("medcentrix_receta.portal_my_recetas", {
            "recetas": recetas,
            "page_name": "receta_list",
            "pager": pager,
            "default_url": "/my/recetas",
        })

    # Los datos clínicos no deben abrirse con un enlace público: la ruta exige
    # iniciar sesión (auth="user") y respeta las reglas de acceso de mediflow.
    @http.route(["/my/recetas/<int:rx_id>"], type="http", auth="user", website=True)
    def portal_my_receta(self, rx_id, access_token=None, report_type=None, download=False, **kw):
        try:
            rx_sudo = self._document_check_access("mediflow.prescription", rx_id)
        except (AccessError, MissingError):
            return request.redirect("/my")

        # La vista previa no exige los datos obligatorios del art. 6, igual que el botón del formulario.
        request.update_context(receta_vista_previa=True)

        if report_type in ("html", "pdf", "text"):
            if report_type == "html":
                request.update_context(receta_responsive=True)
            return self._show_report(
                model=rx_sudo, report_type=report_type,
                report_ref=REPORT_REF, download=download,
            )

        values = self._get_page_view_values(
            rx_sudo, access_token, {"receta": rx_sudo, "page_name": "receta"},
            "my_recetas_history", False, **kw
        )
        return request.render("medcentrix_receta.portal_receta_page", values)