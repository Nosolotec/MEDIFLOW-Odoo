from . import models


def post_init_hook(env):
    # Instalación nueva: alinea las fichas existentes con sus contactos
    env["mediflow.patient"]._align_personal_data_with_partners()
