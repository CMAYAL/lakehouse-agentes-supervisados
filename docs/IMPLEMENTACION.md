# Guía de implementación

Detalle técnico de la arquitectura descrita en el [README](../README.md). Los ejemplos usan nombres ilustrativos (`dev`, `qa`, `prod`, `sp-agente-dev`); ajústalos a tu organización.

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
│   └── contracts/              # Contratos de datos por tabla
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

stages:
- stage: Validar                       # Se ejecuta en cada Pull Request
  jobs:
  - job: validar
    pool: { vmImage: ubuntu-latest }
    variables: [ { group: lakehouse-qa } ]   # credenciales OAuth del sp-cicd-qa
    steps:
    - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh
      displayName: Instalar Databricks CLI
    - script: pip install -r requirements-dev.txt && pytest tests/
      displayName: Pruebas unitarias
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
          - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh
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
          - script: curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh
          - script: databricks bundle deploy -t prod
            displayName: Desplegar en PROD
```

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

- [ ] Service principals creados por ambiente; tokens OAuth de corta duración.
- [ ] Esquema `agent_sandbox` con datos de muestra enmascarados.
- [ ] Máscaras y etiquetas PII aplicadas en las tablas que verá el agente.
- [ ] Ramas protegidas y revisores por carpeta configurados.
- [ ] Environments de QA y PROD con aprobación manual.
- [ ] `settings.json` con la lista `deny` y los agentes por rol en `.claude/agents/`.
- [ ] Línea base de indicadores medida (ver README, sección 8).
- [ ] Límite de rondas de corrección por tarea (recomendado: 3) antes de escalar a una persona.
