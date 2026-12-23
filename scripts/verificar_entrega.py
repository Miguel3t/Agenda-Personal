#!/usr/bin/env python3
"""Lista de verificación automática del proyecto integrador.

Uso: python3 scripts/verificar_entrega.py
Termina con código 1 si algún control obligatorio falla.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
resultados: list[tuple[str, bool, str]] = []


def control(nombre: str, ok: bool, detalle: str = "") -> None:
    resultados.append((nombre, ok, detalle))


def leer_json(ruta: Path):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# 1. Instrucciones
claude_md = RAIZ / "CLAUDE.md"
if claude_md.exists():
    lineas = len(claude_md.read_text(encoding="utf-8").splitlines())
    control("CLAUDE.md con menos de 200 líneas", lineas < 200, f"{lineas} líneas")
else:
    control("CLAUDE.md con menos de 200 líneas", False, "no existe")
reglas = list((RAIZ / ".claude" / "rules").glob("*.md"))
control("Al menos 2 reglas por ruta en .claude/rules/", len(reglas) >= 2, f"{len(reglas)} encontradas")

# 2. Permisos
settings = leer_json(RAIZ / ".claude" / "settings.json")
permisos = (settings or {}).get("permissions", {})
control("settings.json válido con allow, ask y deny",
        all(permisos.get(k) for k in ("allow", "ask", "deny")))
control("Deny protege .env", any(".env" in r for r in permisos.get("deny", [])))
control("defaultMode no es auto ni bypassPermissions",
        permisos.get("defaultMode") not in ("auto", "bypassPermissions"))

# 3. Extensiones
control("Skill /revisar", (RAIZ / ".claude" / "skills" / "revisar" / "SKILL.md").exists())
control("Hook de guardia registrado",
        (RAIZ / ".claude" / "hooks" / "guard.py").exists()
        and "guard.py" in json.dumps((settings or {}).get("hooks", {})))
agentes = list((RAIZ / ".claude" / "agents").glob("*.md"))
control("Al menos 2 subagentes", len(agentes) >= 2, f"{len(agentes)} encontrados")
control("Plugin con plugin.json", any(RAIZ.glob("**/.claude-plugin/plugin.json")))

# 4. MCP sin secretos
mcp_ruta = RAIZ / ".mcp.json"
mcp_texto = mcp_ruta.read_text(encoding="utf-8") if mcp_ruta.exists() else ""
control(".mcp.json existe y usa ${VARIABLE}, sin token escrito",
        bool(mcp_texto) and "${" in mcp_texto
        and not re.search(r"(ghp_|github_pat_)[A-Za-z0-9_]{10,}", mcp_texto))

# 5. Automatización
clasificador = RAIZ / "scripts" / "clasificar.sh"
control("scripts/clasificar.sh con topes (--max-turns y --max-budget-usd)",
        clasificador.exists() and all(x in clasificador.read_text(encoding="utf-8")
                                for x in ("--max-turns", "--max-budget-usd")))
control("Al menos un workflow en .github/workflows/",
        any((RAIZ / ".github" / "workflows").glob("*.yml")))

# 6. Documentos
control("docs/DECISIONES.md", (RAIZ / "docs" / "DECISIONES.md").exists())
control("docs/RIESGOS_Y_COSTOS.md", (RAIZ / "docs" / "RIESGOS_Y_COSTOS.md").exists())

# 7. Seguridad del código y pruebas
claves = [str(p.relative_to(RAIZ)) for p in (RAIZ / "agenda_personal").glob("**/*.py")
          if re.search(r"sk-[A-Za-z0-9_-]{6,}", p.read_text(encoding="utf-8"))]
control("Sin claves escritas en agenda_personal/", not claves, ", ".join(claves))
prueba = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                        capture_output=True, text=True, cwd=RAIZ)
control("Todas las pruebas pasan", prueba.returncode == 0,
        (prueba.stderr.strip().splitlines() or [""])[-1])

ancho = max(len(n) for n, _, _ in resultados)
for nombre, ok, detalle in resultados:
    print(f"{'OK  ' if ok else 'FALTA'}  {nombre.ljust(ancho)}  {detalle}")
fallos = sum(1 for _, ok, _ in resultados if not ok)
print(f"\n{len(resultados) - fallos}/{len(resultados)} controles superados")
sys.exit(1 if fallos else 0)
