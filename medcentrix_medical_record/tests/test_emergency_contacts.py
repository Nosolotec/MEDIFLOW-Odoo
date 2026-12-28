from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestEmergencyContacts(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.nurse = new_test_user(
            cls.env, login="ec_nurse", groups="mediflow.group_mediflow_nurse")
        cls.reception = new_test_user(
            cls.env, login="ec_reception",
            groups="mediflow.group_mediflow_reception")
        cls.patient = cls.env["mediflow.patient"].create({
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-EMERG-001",
        })

    def _add_contact(self, user, **vals):
        values = {"name": "Luis Peralta", "emergency_relationship": "Hermano",
                  "phone": "0999999999", "street": "Av. Bolívar y Sucre"}
        values.update(vals)
        self.patient.with_user(user).write(
            {"emergency_contact_ids": [Command.create(values)]})
        return self.patient.emergency_contact_ids[-1:]

    def test_nurse_creates_contact_with_relationship_and_address(self):
        # Enfermería no tiene permiso sobre Contactos y aun así lo crea
        contact = self._add_contact(self.nurse)
        self.assertEqual(contact.name, "Luis Peralta")
        self.assertEqual(contact.emergency_relationship, "Hermano")
        self.assertEqual(contact.street, "Av. Bolívar y Sucre")
        self.assertEqual(contact.mediflow_emergency_for_id, self.patient)

    def test_reception_creates_contact(self):
        contact = self._add_contact(self.reception)
        self.assertEqual(contact.emergency_relationship, "Hermano")

    def test_nurse_updates_contact(self):
        contact = self._add_contact(self.nurse)
        self.patient.with_user(self.nurse).write({"emergency_contact_ids": [
            Command.update(contact.id, {"emergency_relationship": "Padre"})]})
        self.assertEqual(contact.emergency_relationship, "Padre")

    def test_remove_unlinks_without_deleting(self):
        # Quitarlo de la ficha no borra el contacto de Contactos
        contact = self._add_contact(self.nurse)
        self.patient.with_user(self.nurse).write(
            {"emergency_contact_ids": [Command.delete(contact.id)]})
        self.assertTrue(contact.exists())
        self.assertFalse(contact.mediflow_emergency_for_id)
        self.assertNotIn(contact, self.patient.emergency_contact_ids)

    def test_cannot_edit_contact_of_another_record(self):
        other = self.env["res.partner"].create({"name": "Otro contacto"})
        with self.assertRaises(AccessError):
            self.patient.with_user(self.nurse).write({"emergency_contact_ids": [
                Command.update(other.id, {"name": "Cambiado"})]})
        with self.assertRaises(AccessError):
            self.patient.with_user(self.nurse).write(
                {"emergency_contact_ids": [Command.link(other.id)]})
        self.assertEqual(other.name, "Otro contacto")

    def test_cannot_write_other_contact_fields(self):
        # Solo los campos de la lista se escriben con permisos elevados
        with self.assertRaises(AccessError):
            self._add_contact(self.nurse, vat="0999999999001")

    def test_user_without_patient_access_cannot_add(self):
        employee = new_test_user(self.env, login="ec_employee")
        with self.assertRaises(AccessError):
            self._add_contact(employee)

    def test_main_contact_lists_emergency_contacts(self):
        contact = self._add_contact(self.nurse)
        main = self.patient.partner_id.with_user(self.nurse)
        self.assertEqual(main.mediflow_emergency_contact_ids, contact)

    def test_main_contact_without_emergency_contacts(self):
        self.assertFalse(self.patient.partner_id.mediflow_emergency_contact_ids)

    def test_create_patient_with_emergency_contact(self):
        # mediflow crea el contacto del paciente con los permisos del usuario,
        # así que para crear fichas hace falta el permiso de Contactos.
        nurse = new_test_user(
            self.env, login="ec_nurse_partner",
            groups="mediflow.group_mediflow_nurse,base.group_partner_manager")
        patient = self.env["mediflow.patient"].with_user(nurse).create({
            "first_name": "Rosa",
            "last_name": "Mora",
            "id_type": "passport",
            "national_id": "P-EMERG-002",
            "emergency_contact_ids": [Command.create(
                {"name": "Pedro Mora", "emergency_relationship": "Esposo"})],
        })
        self.assertEqual(
            patient.emergency_contact_ids.emergency_relationship, "Esposo")

    def test_partner_form_groups_by_role(self):
        Partner = self.env["res.partner"]
        arch = Partner.with_user(self.nurse).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertIn('name="emergency_contacts"', arch)
        arch = Partner.with_user(self.reception).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertNotIn('name="emergency_contacts"', arch)
