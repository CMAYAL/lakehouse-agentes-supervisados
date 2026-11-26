# Lakehouse supervisado por agentes de IA

Arquitectura de referencia para automatizar un lakehouse con **agentes de IA (Claude Code)**, manteniendo buenas prácticas de seguridad y el control en manos de las personas.

La referencia está implementada en **AWS + Databricks**, pero el modelo es **aplicable a cualquier nube** (Azure, Google Cloud): cambian los servicios, no los principios. Su insumo principal es un **buen diccionario de datos**.

> **La idea central:** cada rol supervisor tiene un agente asignado. El agente recibe la tarea y la prepara; la persona revisa y aprueba. Ningún agente despliega en producción ni ve secretos.

![Lakehouse supervisado por agentes de IA](img/lakehouse-agentes-supervisados.png)

📘 **Detalle técnico** (permisos, máscaras, secretos, linaje, bundles, CI/CD con aprobaciones y reglas del agente): [docs/IMPLEMENTACION.md](docs/IMPLEMENTACION.md)

---

## 1. Arquitectura base

Una arquitectura medallion convencional, sin cambios en sus componentes:

| Capa | Función | Componentes de referencia |
|---|---|---|
| Fuentes de datos | Origen de la información | Bases relacionales, sistemas legacy, archivos (CSV, JSON, XML), APIs y SaaS |
| Integración | Captura y replicación | CDC / replicación (p. ej. AWS DMS), conectores de ingesta (Lakeflow Connect), streaming (MSK / Kinesis) |
| Bronze | Datos crudos, estructura original | Amazon S3 + Delta Lake |
| Silver | Datos estandarizados y enriquecidos | Amazon S3 + Delta Lake, Databricks |
| Gold | Modelo dimensional, capa de consumo | Databricks SQL Warehouse |
| Productos de datos | Vistas de negocio, data marts, modelos de ML | Databricks, MLflow |
| Consumo | Reportes y aplicaciones | Herramienta de BI, usuarios de negocio, aplicaciones |

Controles transversales: **Unity Catalog** (gobierno y linaje), **IAM, KMS, Secrets Manager, CloudWatch** (seguridad), **repositorio + CI/CD + Databricks Asset Bundles + Jobs** (despliegue).

## 2. El insumo clave: el diccionario de datos

Un agente es tan bueno como el contexto que recibe. Sin un diccionario de datos confiable, el agente adivina; con él, implementa con precisión y respeta las reglas del negocio.

| Lo que contiene el diccionario | Para qué lo usa el agente |
|---|---|
| Definición de negocio de cada tabla y columna | Entender el caso de uso y nombrar correctamente |
| Dueño y dominio | Saber quién aprueba y a quién consultar |
| Clasificación (PII, confidencial, pública) | Proponer máscaras y restricciones de acceso |
| Valores válidos y reglas de calidad | Generar automáticamente las expectativas y pruebas |
| Frecuencia y acuerdos de servicio | Configurar la orquestación y las alertas |
| Relaciones y linaje esperado | Analizar el impacto antes de cada cambio |

**Regla de oro:** si una tabla no está en el diccionario, el agente no la implementa; primero propone su ficha y el data steward la aprueba. El diccionario vive versionado en Git y se sincroniza con el catálogo (comentarios y etiquetas en Unity Catalog). El formato está en la [guía de implementación](docs/IMPLEMENTACION.md).

## 3. Aplicable a cualquier nube

Databricks y Unity Catalog funcionan igual en las tres nubes. Lo que cambia son los servicios de base:

| Función | AWS (referencia) | Azure | Google Cloud |
|---|---|---|---|
| Almacenamiento del lago | Amazon S3 | ADLS Gen2 | Cloud Storage |
| Replicación y CDC | AWS DMS | Azure Data Factory | Datastream |
| Streaming | MSK / Kinesis | Event Hubs | Pub/Sub |
| Identidades | IAM | Microsoft Entra ID | Cloud IAM |
| Llaves de cifrado | KMS | Key Vault | Cloud KMS |
| Secretos | Secrets Manager | Key Vault | Secret Manager |
| Monitoreo | CloudWatch | Azure Monitor | Cloud Monitoring |
| Claude dentro de tu nube | Amazon Bedrock | Microsoft Foundry | Vertex AI |
| Infraestructura como código | Terraform | Terraform | Terraform |
| CI/CD | Azure DevOps, GitHub Actions o GitLab | (igual) | (igual) |

## 4. Cada rol con su agente

| Rol supervisor (aprueba) | Agente asignado (prepara) | Dónde actúa | Qué entrega el agente |
|---|---|---|---|
| Ingeniero de datos | Agente ingeniero de datos | Integración, Bronze, Silver | Ingesta, transformaciones, tests |
| Arquitecto de datos | Agente arquitecto | Gold y diseño general | Análisis de impacto con linaje, modelo dimensional |
| Dueño del producto de datos | Agente de producto | Productos y consumo | Vistas, métricas y data marts documentados |
| Data steward / Gobierno | Agente de gobierno | Todas las capas | Etiquetas PII, dueños, descripciones, máscaras propuestas |
| Seguridad de la información | Agente de seguridad | Todas las capas | Revisión de IAM, cifrado, uso de secretos y costos en cada PR |
| DevOps / Plataforma | Agente de operación | Todas las capas | Diagnóstico de fallos y correcciones propuestas como PR |

La relación siempre es la misma: **la persona asigna la tarea → el agente la prepara → el agente entrega un Pull Request → la persona aprueba.**

## 5. Herramientas que usa el agente para implementar

El agente es **Claude Code**: orquesta subagentes por rol, ejecuta *skills* (flujos repetibles), respeta *hooks* (reglas que bloquean acciones prohibidas) y se conecta a herramientas externas vía **MCP**.

| Herramienta | Para qué la usa el agente | Permiso |
|---|---|---|
| Databricks CLI + Asset Bundles | Define jobs y pipelines como código | Propone (vía PR) |
| Terraform (providers AWS + Databricks) | Infraestructura como código; genera el plan, nunca lo aplica | Solo `plan` |
| PySpark · SQL | Transformaciones y modelos dimensionales | Propone |
| Unity Catalog (vía MCP o tablas de sistema) | Linaje, etiquetas y metadatos para medir el impacto | Lee |
| Git + Pull Requests | Su única vía de escritura, auditada | Propone |
| Servidores MCP de AWS | Documentación y precios oficiales | Lee |
| pytest + expectativas de calidad | Pruebas unitarias y de calidad de datos | Propone |
| CloudWatch | Logs y métricas para diagnosticar fallos | Lee |

## 6. Ciclo de cada cambio

1. **Persona:** asigna la tarea (caso de uso, fuente nueva, incidente).
2. **Agente:** consulta el linaje, prepara la solución y la ejecuta en un *sandbox* con datos enmascarados.
3. **Agentes transversales:** revisan gobierno, seguridad y costos y dejan su informe en el PR.
4. **Persona ✋:** aprueba el Pull Request (revisores obligatorios según lo que toque).
5. **CI/CD:** despliega a QA con su propia identidad y ejecuta pruebas de calidad y reconciliación.
6. **Persona ✋:** valida en QA y autoriza el paso a producción.

```
DEV (trabajan los agentes) → QA (despliega el pipeline) → PRODUCCIÓN (solo con aprobación humana)
```

## 7. Identidades y permisos

Cada identidad es un *service principal* distinto, con tokens OAuth de corta duración.

| Identidad | DEV / sandbox | QA | PROD | Secretos |
|---|---|---|---|---|
| `sp-agente-dev` (agentes) | Metadatos, linaje y muestras enmascaradas; escribe solo en `agent_sandbox` | Sin acceso | Solo metadatos y linaje, sin datos | Nunca ve valores |
| `sp-cicd-qa` (pipeline) | — | Despliega y ejecuta tests | Sin acceso | El entorno los resuelve |
| `sp-cicd-prod` (pipeline) | — | — | Despliega tras aprobación humana | El entorno los resuelve |
| Personas | Según su rol | Validación | Aprueban, no despliegan a mano | Según la política |

## 8. Principios de seguridad

- **Nunca ve secretos.** El código referencia el secreto por nombre (`dbutils.secrets.get(...)`); el valor lo resuelve la plataforma y se oculta en las salidas.
- **La identidad es la frontera.** Las credenciales del agente no pueden desplegar en QA ni PROD ni leer sus secretos; las reglas de Claude Code son una barrera adicional, no la principal.
- **Mínimo privilegio.** Solo lectura, máscaras de columna y filtros de fila en Unity Catalog, una identidad por ambiente. Los agentes no pueden otorgar permisos ni tocar IAM o KMS.
- **Solo propone.** Su única escritura real es un Pull Request: ramas protegidas, revisores obligatorios por carpeta y aprobaciones por ambiente. Nadie aprueba su propio cambio.
- **Escaneos en cada PR.** Secretos filtrados, dependencias vulnerables, infraestructura insegura y código inseguro bloquean el PR automáticamente.
- **El modelo en tu nube.** Claude vía Amazon Bedrock con endpoint privado, para que el tráfico no salga de AWS.
- **Todo queda auditado.** Cada acción con su propia identidad (CloudWatch, registros de auditoría de la plataforma, historial del repositorio).
- **Riesgo a vigilar: instrucciones escondidas en los datos.** Se contiene con solo lectura, *sandbox* sin salida a internet, datos enmascarados y revisión humana.

## 9. Matriz RACI

R = realiza · A = aprueba y responde · C = consultado · I = informado · R\* = el agente prepara el borrador. La responsabilidad final siempre es de una persona.

| Actividad | Producto | Arquitecto | Ingeniero | Gobierno | Seguridad | Plataforma | Agentes |
|---|---|---|---|---|---|---|---|
| Definir el caso de uso | A | R | C | I | — | — | — |
| Análisis de impacto y diseño | I | A | C | C | — | — | R\* |
| Implementar pipeline y tests | — | C | A | — | — | — | R\* |
| Clasificación PII y máscaras | I | C | C | A | C | — | R\* |
| Cambios en IAM, KMS o secretos | — | C | C | — | A | R | — |
| Aprobar Pull Request | — | C | A | C | C | I | — |
| Validar en QA | A | I | R | I | — | I | R\* |
| Paso a producción | I | C | C | I | I | A | — |
| Monitoreo e incidentes | I | — | R | — | I | A | R\* |

## 10. Ventajas frente al proceso manual

| Actividad | Hoy (manual) | Con agentes supervisados | Indicador a medir |
|---|---|---|---|
| Incorporar una fuente nueva | Configuración a mano, documentación al final | Borrador de conector, ingesta y ficha listos para revisar | Días de solicitud a Bronze en QA |
| Linaje y documentación | Se desactualiza | Se genera en cada PR | % de tablas Gold documentadas |
| Calidad de datos | Errores reportados por usuarios | Expectativas y reconciliación en cada despliegue | Incidentes de calidad en producción |
| Seguridad | Revisión al final, por muestreo | Revisión automática en cada PR | Hallazgos detectados antes de QA |
| Migración de sistemas legacy | Comparaciones en hojas de cálculo | Reconciliación automática durante la convivencia | Tablas migradas con reconciliación aprobada |
| Incidentes | Lectura manual de logs | Diagnóstico y corrección propuesta | Tiempo medio de recuperación (MTTR) |

Los indicadores no traen cifras a propósito: se toma una línea base antes del piloto y se compara después.

## 11. Aprobaciones según el riesgo

| Riesgo | Qué toca | Aprobaciones |
|---|---|---|
| 🟢 Bajo | Documentación, comentarios, tests nuevos | 1 (ingeniería de datos) |
| 🟡 Medio | Lógica de Silver o Gold sin datos sensibles | 1 + validación en QA |
| 🔴 Alto | PII, permisos, infraestructura, producción | 2 + Seguridad o Data steward |

Los cambios simples fluyen rápido y la atención humana se concentra donde hay riesgo.

## 12. Mejora continua

**Medir → Aprender → Ajustar → Evaluar.** Se miden las métricas DORA y las del agente (PRs aprobados sin retrabajo, rondas de corrección, defectos en producción). Cada incidente o rechazo se convierte en una regla nueva para los agentes, y un conjunto de tareas de referencia comprueba que ningún ajuste empeora su comportamiento.

## 13. Adopción en tres niveles

1. **Piloto:** los agentes solo leen el repositorio, los contratos de datos y una exportación del linaje, y abren Pull Requests. Sin acceso a la plataforma.
2. **Contexto en vivo:** se habilita la identidad del agente con lectura de metadatos, linaje y muestras enmascaradas. Entran los agentes de gobierno y seguridad.
3. **Automatización continua:** un ticket dispara el flujo completo; el agente ejecuta en el *sandbox* y se suman operación y reconciliación.

---

La imagen se genera con `img/generar_infografia.py` (Python, sin dependencias) y se exporta a PNG con un navegador.

*Arquitectura de referencia conceptual, implementada en AWS y aplicable a otras nubes. La disponibilidad de servicios, los costos y los requisitos regulatorios deben validarse en cada organización.*

## Autor

**Carlos Andrés Maya**: arquitectura de datos, gobierno, calidad y automatización con IA.

¿Tu organización está evaluando cómo llevar la IA a sus procesos de datos de forma segura y gobernada? Conversemos: [LinkedIn](https://www.linkedin.com/in/carlos-andres-maya-b474415a/)

## Licencia

© 2026 Carlos Andres Maya.

- **Documentación e imagen** (`README.md`, `docs/`, `img/*.png`, `img/*.svg`): [Creative Commons Atribución 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.es). Puedes compartirlas y adaptarlas, incluso con fines comerciales, citando al autor, enlazando la licencia e indicando si hiciste cambios. Texto completo en [`LICENSE`](LICENSE).
- **Código** (`img/generar_infografia.py`): licencia [MIT](LICENSE-CODE).
