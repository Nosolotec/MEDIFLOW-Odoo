==========================
MedCentrix Medical Record
==========================

Campos adicionales de la ficha del paciente y de la cita médica de MedCentrix
(``mediflow``).

Datos personales compartidos con el contacto
============================================

La ficha del paciente y su contacto mantienen los mismos datos personales.
Nunca se escribe en una empresa.

* **Estado civil** y **nacionalidad**: campos nuevos de la ficha, junto al
  género. No se guardan en la ficha: se leen y se escriben directamente en el
  contacto (``civil_status_id`` y ``nationality_id``), así que siempre
  coinciden.
* **Género** y **fecha de nacimiento**: mediflow ya los guarda en la ficha, así
  que se copian en los dos sentidos. Lo que se edita en la ficha pasa al
  contacto y lo que se edita en el contacto pasa a sus fichas. Un valor vacío
  (o el género «Desconocido») no borra el del otro lado. Las fichas
  fallecidas o fusionadas no se modifican.
* Al vincular una ficha con un contacto, cada lado completa lo que tenga
  vacío con los datos del otro.

Los roles clínicos pueden editar estos datos desde la ficha aunque no tengan
permiso sobre Contactos.

Al instalar o actualizar el módulo (versión 18.0.1.3.0) se alinean las fichas
existentes con sus contactos: solo se rellenan los vacíos. Si ficha y contacto
tienen valores distintos, no se cambia ninguno y la diferencia queda en el log
del servidor (``WARNING`` con el MRN de la ficha) para revisarla a mano.

Nacimiento y residencia
=======================

Dos secciones nuevas en la ficha, debajo de los datos principales:

* **Nacimiento:** nacionalidad, lugar de nacimiento, provincia, cantón y
  parroquia, fecha de nacimiento y edad. La fecha y la edad se mueven aquí
  desde Identidad. Lugar, provincia, cantón y parroquia de nacimiento son
  datos propios de la ficha.
* **Residencia:** calle principal, calle secundaria, provincia, cantón y
  parroquia son la dirección del contacto: se leen y se escriben en él
  (``street``, ``street2``, ``state_id``, ``city_id``, ``l10n_ec_parish_id``).
  Barrio y referencia de residencia son campos propios de la ficha.

Provincia, cantón y parroquia funcionan en cascada, como en Contactos: elegir
un cantón completa la provincia, y cambiar la provincia o el cantón limpia los
niveles inferiores. Los catálogos son los de Contactos > Configuración >
Localización (``elipsys_l10n_ec_ote``).

Antecedentes
============

Pestaña **Antecedentes** en la ficha, después de Alergias:

* **Antecedentes personales:** texto de varias líneas.
* **Antecedentes familiares:** selección múltiple del catálogo
  MedCentrix > Configuración > Enfermedades de antecedentes familiares. Trae
  las 9 enfermedades del requerimiento. Si una enfermedad no está en el
  catálogo, se escribe y se crea desde la ficha; no hay opción «Otro».

Revisión de órganos y sistemas y examen físico regional
=======================================================

Dos pestañas en la cita médica: **Revisión de órganos y sistemas** como primera
pestaña (10 órganos y sistemas) y **Examen físico regional** después de Signos
vitales (6 regiones). Cada fila se marca CP o SP:

* **CP:** con evidencia de patología. Se describe en la misma fila.
* **SP:** sin evidencia de patología. No se describe.
* Sin marcar equivale a N/A.

La descripción solo se puede escribir con CP; si se cambia a SP o se desmarca,
se borra. Las filas se cargan solas al crear la cita, en el orden del catálogo
MedCentrix > Configuración > Órganos, sistemas y regiones. Para citas creadas
antes de instalar esta versión, o si se agregan ítems al catálogo, el botón
**Cargar ítems** agrega los que falten (solo en citas planificadas o en curso).

Datos adicionales del paciente
==============================

Pestaña **Datos adicionales** en la ficha del paciente, antes de Alergias.
Todos los campos son opcionales.

============================== ====================================== ==============================
Campo                          Tipo                                   Campo técnico
============================== ====================================== ==============================
Autoidentificación étnica      Selección («Definición étnica»)        ``ethnic_identification``
Nacionalidad étnica            Texto                                  ``ethnic_nationality``
Pueblo                         Texto                                  ``ethnic_people``
Nivel de educación             Selección («Nivel de estudios»)        ``education_level``
Estado del nivel de educación  Texto                                  ``education_level_status``
Tipo de empresa de trabajo     Texto                                  ``workplace_type``
Ocupación/profesión principal  Texto                                  ``occupation``
Seguro de salud principal      Texto                                  ``primary_health_insurance``
Seguro de salud secundario     Texto                                  ``secondary_health_insurance``
Tipo de bono que recibe        Texto                                  ``government_bonus_type``
¿Tiene discapacidad?           Sí / No                                ``has_disability``
============================== ====================================== ==============================

Las opciones de las selecciones son las mismas que las de Empleados, copiadas
en el módulo para no depender de Recursos Humanos.

Sincronización con el contacto
------------------------------

La ocupación se copia de la ficha al **Puesto de trabajo** (``function``) del
contacto, con el mismo criterio que mediflow usa para nombre, teléfono y correo:

* Al crear la ficha o cambiarle el contacto, solo se rellena si el contacto lo
  tiene vacío.
* Al editar la ocupación en la ficha, se actualiza el contacto.
* Si la ocupación se borra en la ficha, el contacto conserva su valor.
* Nunca se escribe en una empresa.

La copia se hace con permisos elevados, porque los roles clínicos no tienen
permiso para editar Contactos.

Contactos de emergencia
=======================

Se mantienen como contactos estándar de Odoo (``res.partner``), sin tabla nueva.

* En la pestaña **Contactos de emergencia** de la ficha se agregan las columnas
  **Parentesco** (``emergency_relationship``, campo nuevo del contacto) y
  **Dirección** (``street``, campo estándar).
* En el contacto del paciente, pestaña **Información personal**, el grupo
  **Contactos de emergencia** lista los contactos de emergencia de sus fichas.
  Solo aparece si tiene alguno.
* En el propio contacto de emergencia, la misma pestaña muestra de qué paciente
  es contacto de emergencia y el parentesco.

Recepción, enfermería y médicos no tienen permiso para crear ni editar
Contactos. Si el usuario puede editar la ficha, los contactos de emergencia se
escriben con permisos elevados, solo para crear, editar o quitar los contactos
de esa ficha y solo con los campos de la lista. Quitar un contacto de la lista
lo desvincula de la ficha sin borrarlo de Contactos.

Cita médica: signos vitales y diagnóstico
=========================================

* **Signos vitales:** columna **Frecuencia respiratoria** después de Pulso. El
  campo ya existía en mediflow (``respiratory_rate``); solo no se mostraba.
* **Diagnóstico y plan:** columna **Diagnóstico** al final de la tabla, con
  las opciones Presuntivo y Definitivo (``diagnosis_type`` en
  ``mediflow.problem``). Es opcional y también se ve en el formulario del
  diagnóstico.

Ambos siguen los permisos actuales de signos vitales y diagnósticos de
mediflow (Enfermería, Médico y Administrador).

Permisos
========

Médico, Enfermero y Administrador:
Los datos adicionales los ven y editan Enfermería y los roles superiores. Recepción
y los demás roles no ven la pestaña. El grupo «Contactos de emergencia» del
contacto y la pestaña Antecedentes también son solo para Enfermería y roles
superiores. Las pestañas de revisión de órganos y examen físico siguen los
permisos de signos vitales (Enfermería, Médico, Cumplimiento en lectura y
Administrador). Los catálogos los modifica el Administrador; Enfermería puede
agregar enfermedades nuevas desde la ficha. Nacimiento y residencia son datos de
identificación y los ve quien ve la ficha. Se ajustarán cuando el equipo funcional
complete el documento de permisos.
