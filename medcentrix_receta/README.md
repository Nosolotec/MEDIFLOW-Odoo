# MedCentrix - Receta médica (A.M. 00031-2020)

Este módulo agrega a `mediflow.prescription` el reporte **Imprimir > Receta médica**. Es una hoja A4 horizontal: a la izquierda va la receta y a la derecha las indicaciones desprendibles, separadas por una línea de corte.

## Qué hace
- Imprime todos los campos obligatorios del art. 6 del Acuerdo Ministerial 00031-2020 del MSP.
- Calcula la edad a la fecha de la receta. En menores de 5 años la pone en años y meses.
- Escribe la cantidad en letras (NUEVE, VEINTIUNO…).
- **No deja imprimir si falta un dato obligatorio**: avisa qué falta y en qué medicamento.
- Toma el logo, el nombre, la dirección, el teléfono y la ciudad del centro desde la empresa en Ajustes.

## 1. Ajustar los nombres de los campos (una sola vez)
Abra `models/prescription.py`. Al inicio están cuatro diccionarios:
`PRESCRIPTION_FIELDS`, `PATIENT_FIELDS`, `DOCTOR_FIELDS` y `LINE_FIELDS`.

En cada uno, el valor de la derecha es el nombre técnico del campo en MedCentrix. Cámbielo por el que usa su modelo. Si un campo no existe, el reporte no se cae: el dato sale en blanco y la validación lo marca como faltante.

Los campos asumidos que más probablemente haya que ajustar son estos:

| Dato | Campo asumido |
|---|---|
| Paciente | `patient_id` |
| Fecha de nacimiento | `patient_id.birthdate` |
| Médico | `doctor_id` |
| Registro ACESS | `doctor_id.acess_registry` |
| Teléfono del médico | `doctor_id.mobile` |
| CIE-10 | `diagnosis_code`, `diagnosis` |
| Alergias | `allergies` |
| Signos de alarma | `warning_signs` |
| Recomendaciones | `recommendations` |
| Líneas de medicamentos | `line_ids` |
| Campos de cada línea | `product_id`, `concentration`, `pharmaceutical_form`, `route`, `quantity`, `dose`, `frequency`, `duration` |

Si MedCentrix todavía no tiene alguno de estos campos (por ejemplo, el registro ACESS o los signos de alarma), hay que agregarlo en el módulo MedCentrix y en su formulario.

En `__manifest__.py`, `depends` dice `mediflow`. Si la carpeta de su módulo tiene otro nombre, cámbielo también en `report/receta_report.xml` (`ref="mediflow.model_mediflow_prescription"`).

## 2. Instalar
- **Odoo.sh**: copie la carpeta `medcentrix_receta` al repositorio, junto a la de MedCentrix, y haga push. Luego, en Aplicaciones, use Actualizar lista de aplicaciones y busque "MedCentrix - Receta médica".
- **Servidor propio**: copie la carpeta en la ruta de addons, reinicie Odoo, actualice la lista de aplicaciones e instale.

Requisito: el paquete Python `num2words` (Odoo lo trae por defecto).

## 3. Probar
1. En Ajustes > Empresas, cargue el logo, la dirección, la ciudad y el teléfono del centro.
2. Abra una receta y use Imprimir > Receta médica.
3. Si falta algún dato, aparece un aviso con la lista de lo que falta. Complételo y vuelva a imprimir.
