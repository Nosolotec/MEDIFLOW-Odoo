from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # Actualización desde una versión anterior: alinea las fichas existentes
    # con sus contactos (género y fecha de nacimiento). Solo rellena vacíos.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["mediflow.patient"]._align_personal_data_with_partners()
