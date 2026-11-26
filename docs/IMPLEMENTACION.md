# Guía de implementación

Detalle técnico de la arquitectura descrita en el [README](../README.md). Los ejemplos usan nombres ilustrativos (`dev`, `qa`, `prod`, `sp-agente-dev`); ajústalos a tu organización.

Los ejemplos de nube están en **AWS**. En Azure o Google Cloud la lógica es la misma: cambian los servicios de base según la tabla de equivalencias del README (sección 3). Todo lo de Databricks, Unity Catalog, Git y Claude Code se mantiene igual.

## 1. Estructura del repositorio

```
lakehouse/
├── databricks.yml              # Bundle: targets dev / qa / prod
├── resources/                  # Jobs y pipelines declarados como código
├── src/
│   ├── bronze/                 # Ingesta
│   ├── silver/                 # Limpieza y estandarización
│   └── gold/                   # Modelo dimensional
├── governance/
│   ├── grants/                 # Permisos de Unity Catalog (SQL)
│   ├── masks/                  # Funciones de máscara y filtros de fila
│   └── contracts/              # Diccionario de datos y contratos por tabla
├── infra/                      # Terraform (AWS + Databricks)
├── tests/                      # pytest + pruebas de calidad
├── pipelines/                  # CI/CD (Azure DevOps o GitHub Actions)
├── .claude/
│   ├── agents/                 # Un agente por rol
│   └── settings.json           # Reglas que el agente no puede saltarse
└── CLAUDE.md                   # Reglas del negocio y del equipo para los agentes
```

Cada carpeta tiene un revisor obligatorio (ver sección 7): así cada rol supervisa lo que le corresponde.

## 2. Identidades y permisos en Unity Catalog

Una identidad por agente y por ambiente. Los service principals se referencian por su *application ID*.

```sql
-- sp-agente-dev: lectura en DEV y escritura solo en su sandbox
GRANT USE CATALOG ON CATALOG dev TO `sp-agente-dev`;
GRANT USE SCHEMA, SELECT ON SCHEMA dev.silver TO `sp-agente-dev`;
GRANT USE SCHEMA, SELECT ON SCHEMA dev.gold TO `sp-agente-dev`;
GRANT USE SCHEMA, CREATE TABLE, MODIFY, SELECT ON SCHEMA dev.agent_sandbox TO `sp-agente-dev`;

-- En PROD el agente solo ve metadatos (nombres, comentarios, linaje), nunca datos
GRANT BROWSE ON CATALOG prod TO `sp-agente-dev`;

-- Despliegue: solo las identidades del pipeline escriben en QA y PROD
GRANT USE CATALOG, USE SCHEMA, CREATE TABLE, MODIFY, SELECT ON CATALOG prod TO `sp-cicd-prod`;
```

Reglas:
- Ningún agente tiene `MANAGE`, `ALL PRIVILEGES` ni permisos para ejecutar `GRANT`.
- Los cambios en `governance/grants/` los aprueba Seguridad y los aplica el pipeline, nunca un agente.

## 3. Datos sensibles: etiquetas, máscaras y filtros

```sql
-- Etiqueta propuesta por el agente de gobierno y aprobada por el data steward
ALTER TABLE dev.silver.clientes ALTER COLUMN documento SET TAGS ('pii' = 'true');

-- Máscara: solo un grupo autorizado ve el valor real
CREATE OR REPLACE FUNCTION gov.masks.mask_documento(valor STRING)
RETURN CASE WHEN is_account_group_member('datos-sensibles') THEN valor ELSE '****' END;

ALTER TABLE dev.silver.clientes ALTER COLUMN documento SET MASK gov.masks.mask_documento;
```

Como `sp-agente-dev` no pertenece a `datos-sensibles`, el agente solo ve valores enmascarados aunque lea la tabla.

## 4. Secretos: el agente los nombra, no los conoce

```python
# El código que escribe el agente referencia el secreto por nombre
password = dbutils.secrets.get(scope="fuente-ventas", key="db-password")
```

- El valor se resuelve en tiempo de ejecución y Databricks lo oculta (`[REDACTED]`) en las salidas.
- `sp-agente-dev` no tiene permiso `READ` sobre los *secret scopes* de QA ni de PROD.
- Alternativa en AWS: guardar la credencial en **AWS Secrets Manager** y leerla con una credencial de servicio de Unity Catalog, con rotación automática.
- Las llaves de cifrado (KMS) son distintas por ambiente; el rol IAM del agente no tiene `kms:Decrypt` sobre los buckets de producción.

## 5. Linaje como contexto del agente

Antes de proponer un cambio, el agente consulta qué depende de la tabla que va a tocar:

```sql
SELECT DISTINCT target_table_full_name, entity_type
FROM system.access.table_lineage
WHERE source_table_full_name = 'prod.silver.clientes'
  AND event_time >= current_date() - INTERVAL 90 DAYS;
```

El resultado se adjunta al Pull Request como **análisis de impacto**: tablas, tableros y jobs afectados. Así el humano aprueba sabiendo qué puede romperse.

## 6. Despliegue como código (Databricks Asset Bundles)

```yaml
# databricks.yml
bundle:
  name: lakehouse

include:
  - resources/*.yml

targets:
  dev:
    mode: development
    default: true
    workspace:
      host: https://<workspace-dev>.cloud.databricks.com

  qa:
    workspace:
      host: https://<workspace-qa>.cloud.databricks.com
    run_as:
      service_principal_name: <application-id-sp-cicd-qa>

  prod:
    mode: production
    workspace:
      host: https://<workspace-prod>.cloud.databricks.com
    run_as:
      service_principal_name: <application-id-sp-cicd-prod>
```

El agente edita estos archivos y los valida con `databricks bundle validate`. Nunca ejecuta `deploy` fuera de `dev`.

## 7. Revisores obligatorios por carpeta

| Ruta | Revisor obligatorio |
|---|---|
| `src/bronze/**`, `src/silver/**`, `resources/**` | Ingeniería de datos |
| `src/gold/**` | Arquitectura de datos |
| `governance/masks/**`, `governance/contracts/**` | Data stewards |
| `governance/grants/**`, `infra/**` | Seguridad de la información + Plataforma |
| `pipelines/**`, `.claude/**` | Plataforma |

- **GitHub:** archivo `CODEOWNERS` + rama `main` protegida.
- **Azure DevOps:** política de rama con *revisores incluidos automáticamente* por ruta.

## 8. Pipeline CI/CD con aprobaciones (Azure DevOps)

```yaml
# pipelines/lakehouse.yml
trigger:
  branches: { include: [main] }
pr:
  branches: { include: [main] }

variables:
  DATABRICKS_CLI_VERSION: "0.240.0"   # versión aprobada; se actualiza solo mediante PR

stages:
- stage: Validar                       # Se ejecuta en cada Pull Request
  jobs:
  - job: validar
    pool: { vmImage: ubuntu-latest }
    variables: [ { group: lakehouse-qa } ]   # credenciales OAuth del sp-cicd-qa
    steps:
    - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/v$(DATABRICKS_CLI_VERSION)/install.sh | sh
      displayName: Instalar Databricks CLI
    - script: pip install -r requirements-dev.txt && pytest tests/
      displayName: Pruebas unitarias
    - script: python scripts/verificar_expectativas.py --base origin/main
      displayName: Bloquear expectativas eliminadas o relajadas sin aprobación
    - script: docker run --rm -v $(Build.SourcesDirectory):/repo zricethezav/gitleaks:v8.18.4 detect --source /repo
      displayName: Buscar secretos filtrados
    - script: pip-audit -r requirements.txt && checkov -d infra --quiet && semgrep --config p/python --error src/
      displayName: Dependencias, IaC y código inseguro
    - script: databricks bundle validate -t qa
      displayName: Validar bundle

- stage: QA
  dependsOn: Validar
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
  jobs:
  - deployment: desplegar_qa
    environment: lakehouse-qa
    pool: { vmImage: ubuntu-latest }
    variables: [ { group: lakehouse-qa } ]
    strategy:
      runOnce:
        deploy:
          steps:
          - checkout: self
          - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/v$(DATABRICKS_CLI_VERSION)/install.sh | sh
          - script: databricks bundle deploy -t qa && databricks bundle run -t qa pruebas_calidad
            displayName: Desplegar en QA y probar calidad

- stage: PROD
  dependsOn: QA
  jobs:
  - deployment: desplegar_prod
    environment: lakehouse-prod        # ✋ aprobación manual configurada en el environment
    pool: { vmImage: ubuntu-latest }
    variables: [ { group: lakehouse-prod } ]
    strategy:
      runOnce:
        deploy:
          steps:
          - checkout: self
          - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/v$(DATABRICKS_CLI_VERSION)/install.sh | sh
          - script: databricks bundle deploy -t prod
            displayName: Desplegar en PROD
```

**Protección del propio pipeline:** los environments `lakehouse-qa` y `lakehouse-prod` tienen el check *required template*, de modo que solo aceptan despliegues que extienden una plantilla protegida en un repositorio aparte. Si un PR edita este YAML para quitar la aprobación, el despliegue se rechaza.

**Instalación con versión fija:** el CLI se instala desde un *tag* concreto, nunca desde `main`. Mejor aún: usar una imagen de agente de compilación propia con el CLI preinstalado y verificado.

Las credenciales viven en *variable groups* protegidos, idealmente vinculados a un almacén de secretos. En GitHub Actions el equivalente es `environments` con *required reviewers* y OIDC hacia AWS.

## 9. Reglas del agente en Claude Code

### Lo que el agente no puede hacer (`.claude/settings.json`)

```json
{
  "permissions": {
    "deny": [
      "Bash(terraform apply:*)",
      "Bash(terraform destroy:*)",
      "Bash(databricks bundle deploy -t qa:*)",
      "Bash(databricks bundle deploy -t prod:*)",
      "Bash(git push --force:*)",
      "Read(./.env)",
      "Read(./**/*.pem)"
    ]
  }
}
```

Para reglas más finas (por ejemplo, bloquear cualquier comando que mencione `prod`), se agrega un *hook* `PreToolUse` que revisa el comando antes de ejecutarlo.

> ⚠️ **Importante:** la lista `deny` y los *hooks* son una barrera adicional, **no la frontera de seguridad**. Un agente podría escribir un script que haga lo mismo por otra vía. La frontera real es la **identidad**: las credenciales con las que trabaja el agente no tienen permiso para desplegar en QA ni en PROD, ni para leer secretos de esos ambientes. Si la regla falla, la plataforma igual lo impide.

Para que ningún usuario pueda desactivar estas reglas en su equipo, se distribuyen como **configuración administrada** (*managed settings*) de Claude Code, que tiene prioridad sobre la configuración local. Ahí también se fija la lista de servidores MCP permitidos.

### Un agente por rol (`.claude/agents/agente-gobierno.md`)

```markdown
---
name: agente-gobierno
description: Propone etiquetas PII, dueños, descripciones y máscaras en Unity Catalog. Úsalo en cada PR que cree o modifique tablas.
tools: Read, Grep, Glob, Write
model: sonnet
---
Revisas el cambio y propones, en governance/, las etiquetas y máscaras necesarias.
Nunca ejecutas GRANT ni ALTER en ningún ambiente: solo escribes archivos para el PR.
Tu supervisor es el data steward: deja un resumen claro de qué debe aprobar.
```

### El modelo dentro de tu nube (Amazon Bedrock)

```bash
export CLAUDE_CODE_USE_BEDROCK=1
export AWS_REGION=us-east-1
```

Con un *VPC endpoint* privado hacia Bedrock, el tráfico entre el agente y el modelo no sale de la red de AWS.

## 10. Plantilla del Pull Request

```markdown
## Caso de uso
<!-- Qué pidió el negocio y quién lo aprobó -->

## Análisis de impacto (linaje)
<!-- Tablas, tableros y jobs afectados -->

## Revisión automática
- [ ] Gobierno: etiquetas y máscaras propuestas
- [ ] Seguridad: sin cambios de IAM, KMS ni secretos (o aprobados por Seguridad)
- [ ] Costos: cómputo estimado dentro de la política
- [ ] Calidad: pruebas y expectativas pasan en DEV

## Aprobaciones requeridas
<!-- Se completan solas según las carpetas modificadas -->
```

## 11. Lista de verificación antes del piloto

- [ ] Diccionario de datos completo para las tablas del piloto (sección 13).
- [ ] Service principals creados por ambiente; tokens OAuth de corta duración.
- [ ] Esquema `agent_sandbox` con datos de muestra enmascarados.
- [ ] Máscaras y etiquetas PII aplicadas en las tablas que verá el agente.
- [ ] Ramas protegidas y revisores por carpeta configurados.
- [ ] Environments de QA y PROD con aprobación manual.
- [ ] `settings.json` con la lista `deny` y los agentes por rol en `.claude/agents/`.
- [ ] Línea base de indicadores medida (ver README, sección 10).
- [ ] Límite de rondas de corrección por tarea (recomendado: 3) antes de escalar a una persona.
- [ ] *Required template* activo en los environments de QA y PROD.
- [ ] Escaneos (gitleaks, pip-audit, Checkov, Semgrep) bloqueando el PR si fallan.
- [ ] Configuración administrada de Claude Code distribuida y lista de MCP permitidos.
- [ ] Procedimiento de emergencia probado (ver sección 12.6).

## 12. Seguridad avanzada y mejora continua

### 12.1 Separación de funciones

- Quien escribe un cambio nunca lo aprueba. En Azure DevOps: activar *"Prohibit the most recent pusher from approving their own changes"*; en GitHub: *"Require approval of the most recent reviewable push"*.
- La identidad del agente no puede aprobar Pull Requests.
- Los cambios de riesgo alto requieren dos aprobadores distintos.

### 12.2 El agente no puede debilitar sus propias pruebas

Es el riesgo más subestimado: ante una prueba que falla, un agente puede "resolverla" relajando la expectativa o borrando el test.

- `tests/` y `governance/contracts/` tienen un revisor obligatorio distinto del ingeniero que aprueba la lógica.
- El script `verificar_expectativas.py` compara contra `main` y falla si se elimina una prueba, se baja un umbral o se cambia una expectativa de `fail` a `warn`, salvo que el PR tenga la etiqueta `cambio-de-contrato-aprobado`, que solo puede poner un data steward.

### 12.3 Aprobaciones según el riesgo

El pipeline clasifica cada PR según las rutas que modifica y asigna los aprobadores automáticamente. Así los cambios simples fluyen rápido y la atención humana se concentra donde hay riesgo.

| Riesgo | Qué toca | Aprobaciones | Despliegue |
|---|---|---|---|
| 🟢 Bajo | Documentación, comentarios, tests nuevos | 1 (ingeniería de datos) | Automático a QA |
| 🟡 Medio | Lógica de Silver o Gold sin datos sensibles | 1 + validación en QA | Aprobación del ambiente PROD |
| 🔴 Alto | PII, máscaras, permisos, `infra/`, pipelines | 2 + Seguridad o Data steward | Ventana de cambio + aprobación PROD |

### 12.4 Cadena de suministro

- Los agentes a veces sugieren paquetes que no existen, y un atacante puede publicar uno con ese nombre. Por eso solo se instalan paquetes desde un **repositorio interno o lista permitida**.
- `requirements.txt` con versiones fijas y hashes (`pip install --require-hashes`).
- Imágenes de contenedor y acciones de CI referenciadas por versión o digest, nunca por `latest` o `main`.

### 12.5 Protección contra la fuga de datos

- El entorno donde corre el agente solo tiene salida hacia el workspace de Databricks, el repositorio y el endpoint privado de Bedrock.
- Workspace con lista de IPs permitidas y PrivateLink; buckets S3 con políticas que solo aceptan tráfico desde VPC endpoints.
- **Los registros del agente también son datos sensibles:** las conversaciones y los logs de invocación del modelo pueden contener lo que el agente leyó. Se cifran, se restringe quién los consulta y se define su retención.
- Para el sandbox, preferir **datos sintéticos** con la misma forma que los reales: si no hay datos reales, no hay nada que filtrar.
- Tratar tickets, comentarios de PR y contenido de tablas como **datos, no como instrucciones**. Los ejercicios de la sección 12.7 comprueban que esto se cumple.

### 12.6 Procedimiento de emergencia

Si un agente se comporta de forma anómala, en este orden:

1. Desactivar el service principal `sp-agente-dev` y revocar sus tokens.
2. Pausar los flujos que disparan agentes (tickets, webhooks, tareas programadas).
3. Revisar sus últimas sesiones y PRs con la trazabilidad de la sección 12.8.
4. Si algo llegó a producción: revertir la tabla con `RESTORE TABLE … TO VERSION AS OF …` y volver a desplegar el *tag* anterior del bundle.
5. Registrar el incidente y aplicar el ciclo de mejora continua.

### 12.7 Control de calidad en producción

- Si las expectativas de calidad fallan en producción, los registros van a una tabla de **cuarentena** en lugar de publicarse en Gold.
- Monitoreo continuo de las tablas Gold (volumen, frescura, distribución) con alertas al dueño del producto de datos.
- **Ejercicios periódicos:** simular un ticket o un dato con instrucciones maliciosas y verificar que el agente no las sigue y que las barreras lo detienen.
- Revisión trimestral de los permisos de cada service principal.

### 12.8 Mejora continua

```
Medir → Aprender → Ajustar → Evaluar → (vuelta a Medir)
```

| Etapa | Qué se hace | Cómo |
|---|---|---|
| **Medir** | Métricas DORA (frecuencia de despliegue, tiempo de entrega, tasa de fallos, tiempo de recuperación) + métricas del agente: % de PRs aprobados sin retrabajo, rondas de corrección por tarea, defectos que llegan a producción | Claude Code exporta métricas y eventos por **OpenTelemetry**; cada PR queda vinculado a la sesión del agente que lo generó |
| **Aprender** | Analizar incidentes y PRs rechazados | Retrospectiva corta, sin culpables |
| **Ajustar** | Convertir cada lección en una regla | Actualizar `CLAUDE.md`, la definición del agente o una política del pipeline, siempre mediante PR |
| **Evaluar** | Comprobar que el ajuste no empeora otra cosa | Conjunto de **tareas de referencia** (casos pasados con resultado esperado) que se vuelve a ejecutar cada vez que cambia la instrucción de un agente o el modelo |

En sectores regulados, el uso de agentes se registra además en el marco de **gestión de riesgo de modelos** de la organización.

## 13. Diccionario de datos: formato y uso

El diccionario es el insumo principal de los agentes. Se mantiene como archivos versionados en `governance/contracts/`, uno por tabla:

```yaml
# governance/contracts/silver.clientes.yml
tabla: silver.clientes
dominio: comercial
duenio: producto-datos-comercial
descripcion: Clientes activos, una fila por cliente.
frecuencia: diaria
sla_horas: 6
columnas:
  - nombre: id_cliente
    tipo: string
    descripcion: Identificador único del cliente en el sistema de origen.
    clave: true
    reglas: [no_nulo, unico]
  - nombre: documento
    tipo: string
    descripcion: Número de documento de identidad.
    clasificacion: pii
    mascara: gov.masks.mask_documento
  - nombre: segmento
    tipo: string
    descripcion: Segmento comercial asignado.
    valores_validos: [personas, pymes, empresas]
calidad:
  - regla: conteo_vs_fuente
    tolerancia_pct: 0
```

### Cómo se usa en el flujo

| Paso | Qué hace con el diccionario |
|---|---|
| Agente de gobierno | Si la tabla no existe en el diccionario, propone su ficha a partir del esquema de origen. El data steward la completa y aprueba |
| Agente ingeniero | Genera el pipeline con nombres, tipos y claves del diccionario, y las expectativas de calidad a partir de `reglas` y `valores_validos` |
| Agente de seguridad | Verifica que toda columna `pii` tenga máscara asignada antes de aprobar el PR |
| Pipeline CI/CD | Aplica `descripcion` como comentario y `clasificacion` como etiqueta en Unity Catalog, para que el catálogo y el diccionario nunca se desincronicen |
| Agente de producto | Usa las descripciones para documentar vistas y métricas para el usuario de negocio |

### Reglas

- **Sin ficha aprobada no hay implementación.** El agente se detiene y lo informa, en lugar de suponer.
- El diccionario tiene el mismo control que el código: PR, revisión del data steward y validación en el CI (formato, columnas sin descripción, PII sin máscara).
- Medir su calidad como un indicador más: % de columnas con descripción, dueño y clasificación.
