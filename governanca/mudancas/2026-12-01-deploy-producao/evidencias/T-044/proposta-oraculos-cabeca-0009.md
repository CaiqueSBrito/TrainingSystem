# T-044 — proposta de compatibilidade dos oráculos de migração

**Não executado.** Diff proposto, não aplicado nem autorizado. Os casos históricos e os manifestos T-044/T-047 não mudam nesta retomada. Não integrar `0009` ao checkout candidato enquanto as asserções de cabeça `0008` abaixo invalidarem a suíte. Não usar skip/xfail, reclassificar a evidência histórica nem alterar os casos para obter aprovação.

O caso T-024 continua migrando de banco vazio até `0008`, provando forma do schema de autenticação, recusa de downgrade com conta e preservação do snapshot com revisão `0008`. O caso T-028 mantém a cadeia `0008 → 0007 → 0006`, versão e hash do Procrastinate, além dos demais testes de migração/downgrade explícitos. A garantia retirada dos dois casos, «cabeça única atual», passa a um caso T-044 novo e separado, com versão e pai explícitos (não calcula o resultado esperado a partir do próprio código examinado).

```diff
diff --git a/packages/lineage/tests/test_auth_migration.py b/packages/lineage/tests/test_auth_migration.py
--- a/packages/lineage/tests/test_auth_migration.py
+++ b/packages/lineage/tests/test_auth_migration.py
@@ -1,19 +1,12 @@
-"""T-024 R3: cabeça explícita e recusa do downgrade com conta, antes do código."""
+"""T-024 R3: revisão 0008 e recusa do downgrade com conta."""
 
-from pathlib import Path
 from uuid import uuid4
 
-from alembic.config import Config
-from alembic.script import ScriptDirectory
 import pytest
 from sqlalchemy import create_engine, inspect, text
 from sqlalchemy.exc import DBAPIError
 from training_lineage import create_lineage_engine, migrate
-import training_lineage.migration as migration_module
 
 
-def test_auth_head_is_0008_and_occupied_downgrade_preserves_data():
-    config = Config()
-    config.set_main_option('script_location', str(Path(migration_module.__file__).with_name('migrations')))
-    assert ScriptDirectory.from_config(config).get_current_head() == '0008'
+def test_auth_0008_occupied_downgrade_preserves_data():
     admin = create_lineage_engine()
@@ -24,3 +17,3 @@
     try:
-        migrate(engine, 'head')
+        migrate(engine, '0008')
         from training_lineage.tables import auth_access_token
diff --git a/packages/lineage/tests/test_worker_migrations_t028.py b/packages/lineage/tests/test_worker_migrations_t028.py
--- a/packages/lineage/tests/test_worker_migrations_t028.py
+++ b/packages/lineage/tests/test_worker_migrations_t028.py
@@ -51,9 +51,8 @@
-def test_WRK_JOB_001_linear_head_and_frozen_schema():
+def test_WRK_JOB_001_0008_ancestry_and_frozen_schema():
     from procrastinate.schema import SchemaManager
     directory = Path(migration_module.__file__).with_name('migrations')
     config = Config()
     config.set_main_option('script_location', str(directory))
     script = ScriptDirectory.from_config(config)
-    assert script.get_heads() == ['0008']
     assert script.get_revision('0008').down_revision == '0007'
     assert script.get_revision('0007').down_revision == '0006'
diff --git a/packages/lineage/tests/test_erasure_migration_head_t044.py b/packages/lineage/tests/test_erasure_migration_head_t044.py
new file mode 100644
--- /dev/null
+++ b/packages/lineage/tests/test_erasure_migration_head_t044.py
@@ -0,0 +1,14 @@
+from pathlib import Path
+
+from alembic.config import Config
+from alembic.script import ScriptDirectory
+
+import training_lineage.migration as migration_module
+
+
+def test_DEP_LGPD_001_0009_is_the_single_head_after_0008():
+    config = Config()
+    config.set_main_option('script_location', str(Path(migration_module.__file__).with_name('migrations')))
+    script = ScriptDirectory.from_config(config)
+    assert script.get_heads() == ['0009']
+    assert script.get_revision('0009').down_revision == '0008'
```

A decisão humana precisaria abranger a alteração do caso congelado T-028 e os casos impactados, separada da dispensa temporária e dos quatro manifestos vigentes. O diff não adiciona teste ao pacote vigente e não substitui a prova focal real em PostgreSQL isolado. O ajuste da constante de startup do worker, de `0008` para `0009`, pertence ao diff de produto da migração, não a este diff de casos.

## Preparação sob autonomia delegada — sem aplicar a proposta

Na prorrogação de G1–G4 até 23:59:59 de 2026-12-14 UTC−03:00, o escopo delegado aqui é preparar o diff e vincular os candidatos a hashes, não substituir os originais. Derivação em memória sobre os conteúdos originais: todas as âncoras e contagens de hunks conferiram e os três textos candidatos compilaram sintaticamente; nenhuma versão candidata foi escrita em caminhos de testes, executada ou integrada. Não se altera o `casos_aprovados` de T-028 ou os manifestos T-044/T-047.

| Arquivo | SHA-256 original | SHA-256 proposto, não aplicado |
| --- | --- | --- |
| `test_auth_migration.py` | `e7a4d318b495dcd37be3ff5f62f3db8e7007e433b623ae2b373c3e446b78dca2` | `61b2b9c53dfe64fdc0335b6ad37a0da7c76165ebc080d2b326bd0846e244978f` |
| `test_worker_migrations_t028.py` | `ed2019c26bb3feead76d49d243f88e98ca778eab67b0fe51aae609eb2f440345` | `4d01b09f12b2f793e98c44a55d004972769401fc789efc820494261641bfa113` |
| `test_erasure_migration_head_t044.py` | novo | `e3ba1dcccc8522fd8b8dd5a82b94f9bd97b7a8f5f93c5b7a6061eb6188438916` |
