from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestBirthResidence(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.nurse = new_test_user(
            cls.env, login="br_nurse", groups="mediflow.group_mediflow_nurse")
        cls.patient = cls.env["mediflow.patient"].create({
            "first_name": "Ana",
            "last_name": "Peralta",
            "id_type": "passport",
            "national_id": "P-BR-001",
        })
        Parish = cls.env["l10n.ec.parish"]
        cls.parish = Parish.search([], limit=1)
        cls.city = cls.parish.city_id
        cls.state = cls.city.state_id
        cls.other_city = cls.env["res.city"].search(
            [("state_id", "!=", cls.state.id), ("country_id.code", "=", "EC")], limit=1)

    def test_birth_data_is_stored(self):
        self.patient.write({
            "birth_place": "Hospital del Día",
            "birth_state_id": self.state.id,
            "birth_city_id": self.city.id,
            "birth_parish_id": self.parish.id,
        })
        self.assertEqual(self.patient.birth_parish_id, self.parish)
        # Nacimiento es dato propio de la ficha: no toca la dirección
        self.assertFalse(self.patient.partner_id.l10n_ec_parish_id)

    def test_birth_cascade_in_form(self):
        with Form(self.patient) as form:
            form.birth_city_id = self.city
            self.assertEqual(form.birth_state_id, self.state)
            form.birth_parish_id = self.parish
            # Otro cantón limpia la parroquia; otra provincia limpia el cantón
            form.birth_city_id = self.other_city
            self.assertFalse(form.birth_parish_id)
            form.birth_state_id = self.state
            self.assertFalse(form.birth_city_id)

    def test_residence_written_on_contact(self):
        self.patient.with_user(self.nurse).write({
            "residence_street": "Av. Bolívar",
            "residence_street2": "Sucre",
            "residence_state_id": self.state.id,
            "residence_city_id": self.city.id,
            "residence_parish_id": self.parish.id,
            "neighborhood": "Centro",
            "residence_reference": "Frente al parque",
        })
        partner = self.patient.partner_id
        self.assertEqual(partner.street, "Av. Bolívar")
        self.assertEqual(partner.street2, "Sucre")
        self.assertEqual(partner.state_id, self.state)
        self.assertEqual(partner.city_id, self.city)
        self.assertEqual(partner.city, self.city.name)
        self.assertEqual(partner.country_id.code, "EC")
        self.assertEqual(partner.l10n_ec_parish_id, self.parish)
        self.assertEqual(self.patient.neighborhood, "Centro")

    def test_residence_read_from_contact(self):
        self.patient.partner_id.write({"street": "Calle 10 de Agosto"})
        self.assertEqual(self.patient.residence_street, "Calle 10 de Agosto")

    def test_residence_cascade_in_form(self):
        with Form(self.patient) as form:
            form.residence_city_id = self.city
            self.assertEqual(form.residence_state_id, self.state)
            form.residence_parish_id = self.parish
            form.residence_city_id = self.other_city
            self.assertFalse(form.residence_parish_id)

    def test_form_sections_order(self):
        from lxml import etree
        arch = self.env["mediflow.patient"].with_user(self.nurse).get_views(
            [(False, "form")])["views"]["form"]["arch"]
        doc = etree.fromstring(arch)
        self.assertEqual(
            [node.get("name") for node in doc.xpath("//group[@name='birth']/field")],
            ["nationality_id", "birth_place", "birth_state_id", "birth_city_id",
             "birth_parish_id", "birthdate", "age"])
        # Fecha de nacimiento y edad ya no están en Identidad
        self.assertEqual(len(doc.xpath("//field[@name='birthdate']")), 1)
        self.assertEqual(
            [node.get("name") for node in doc.xpath("//notebook/page")][:3],
            ["additional_data", "allergies", "medical_history"])
