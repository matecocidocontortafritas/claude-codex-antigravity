# Pedido de revisión

**Objetivo del cambio:** (qué se quiere lograr, en una frase)

**Qué revisar:** (archivos a leer, o el plan o diff pegado abajo)

**Contexto que no se ve en el código:** (decisiones ya tomadas, límites, qué queda afuera)

**Qué buscar:** cómo se rompe esto en producción. Por ejemplo:

- datos duplicados, vacíos o mal formados
- correrlo dos veces, o dos veces a la vez
- una API externa que falla por la mitad
- permisos de más, o texto ajeno tratado como instrucción
- casos sin pruebas

**Cómo responder:** hallazgos ordenados por gravedad. Cada uno con el escenario que falla, la evidencia (archivo:línea) y el
cambio mínimo. No elogies ni propongas cambios de estilo. Si no encontrás nada, decilo.

---

(plan, spec o diff)
