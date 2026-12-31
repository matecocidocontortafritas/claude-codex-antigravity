## Claude + Codex + Gemini

Claude reparte el trabajo con la skill `equipo-ia`. Codex y Gemini hacen solo el pedido que reciben y no delegan en otros agentes.

| Tarea | Programa | Revisa |
|---|---|---|
| Chica | Claude | Claude corre las pruebas |
| Larga, de bajo riesgo | Codex | Claude |
| Riesgosa (dinero, datos de clientes, producción, APIs externas) | Codex o Claude | Codex la spec, Gemini el diff final, Claude verifica |
| Codex sin cuota | Gemini, en partes acotadas; después Claude | Claude |

- La tabla supone que están los tres. Si hay uno solo, programa o revisa ese, y Claude cubre lo que falte.
- Usá la cuota incluida sin pedir permiso: primero Codex, después Gemini, y Claude termina lo que quede. Esto no autoriza a
  comprar créditos, asientos ni uso extra.
- Salvo en tareas chicas, quien programa no es el único que revisa.
- Nunca dos agentes escribiendo a la vez en la misma carpeta.
- Claude verifica cada hallazgo contra el código, revisa el diff y corre las pruebas antes de dar algo por bueno.
- Si uno se queda sin cuota, seguí con lo que haya y avisá.
- Nunca les pases secretos ni datos de clientes. Delegar no reemplaza mi OK para publicar, gastar, borrar o tocar datos de clientes.
