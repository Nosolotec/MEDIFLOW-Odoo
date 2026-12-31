from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPatientAdditionalData(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Patient = cls.env["mediflow.patient"]
        cls.nurse = new_test_user(
            cls.env, login="mr_nurse", groups="mediflow.group_mediflow_nurse")
        cls.reception = new_test_user(
            cls.env, login="mr_reception",
            groups="mediflow.group_mediflow_reception")

    def _create_patient(self, **vals):
        # Pasaporte para no depender de una cédula válida en cada prueba
        defaults = {
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-%s" % len(self.Patient.search([])),
        }
        defaults.update(vals)
        return self.Patient.create(defaults)

    def test_additional_data_is_stored(self):
        patient = self._create_patient(
            ethnic_identification="montubio",
            ethnic_nationality="Kichwa",
            ethnic_people="Saraguro",
            education_level="bachelor",
            education_level_status="Completo",
            workplace_type="Privada",
            primary_health_insurance="IESS",
            secondary_health_insurance="Privado",
            government_bonus_type="Bono de Desarrollo Humano",
            has_disability="no",
        )
        self.assertEqual(patient.ethnic_identification, "montubio")
        self.assertEqual(patient.education_level, "bachelor")
        self.assertEqual(patient.has_disability, "no")
        self.assertEqual(patient.primary_health_insurance, "IESS")

    def test_occupation_filled_on_new_contact(self):
        patient = self._create_patient(occupation="Docente")
        self.assertEqual(patient.partner_id.function, "Docente")

    def test_occupation_does_not_overwrite_contact_on_create(self):
        # Al crear la ficha, igual que mediflow, solo se rellena lo vacío
        partner = self.env["res.partner"].create(
            {"name": "Peralta Ana", "function": "Comerciante"})
        patient = self._create_patient(partner_id=partner.id, occupation="Docente")
        self.assertEqual(patient.partner_id, partner)
        self.assertEqual(partner.function, "Comerciante")

    def test_occupation_change_updates_contact(self):
        patient = self._create_patient(occupation="Docente")
        patient.occupation = "Enfermera"
        self.assertEqual(patient.partner_id.function, "Enfermera")

    def test_empty_occupation_keeps_contact_function(self):
        patient = self._create_patient(occupation="Docente")
        patient.occupation = False
        self.assertEqual(patient.partner_id.function, "Docente")

    def test_new_partner_gets_occupation_only_if_empty(self):
        patient = self._create_patient(occupation="Docente")
        empty = self.env["res.partner"].create({"name": "Contacto vacío"})
        patient.partner_id = empty
        self.assertEqual(empty.function, "Docente")

    def test_nurse_edits_occupation_without_contact_rights(self):
        # Enfermería no tiene permiso para editar Contactos:
        # la copia al contacto se hace con permisos elevados.
        patient = self._create_patient()
        patient.with_user(self.nurse).write({"occupation": "Chofer"})
        self.assertEqual(patient.partner_id.function, "Chofer")

    def test_reception_has_no_access_to_additional_data(self):
        # Provisional hasta que el equipo funcional defina el acceso
        patient = self._create_patient(occupation="Docente")
        with self.assertRaises(AccessError):
            patient.with_user(self.reception).read(["occupation"])

    def test_reception_form_hides_additional_data_page(self):
        # Recepción sigue abriendo la ficha, pero sin la pestaña nueva
        arch = self.Patient.with_user(self.reception).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertNotIn('name="additional_data"', arch)
        arch = self.Patient.with_user(self.nurse).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertIn('name="additional_data"', arch)
