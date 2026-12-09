---
name: directrices
description: Gestiona las directrices del mono, las indicaciones permanentes del abogado sobre cómo debe hacer las cosas. Úsala cuando el abogado diga «mono, a partir de ahora…» o «de ahora en adelante…», pregunte «¿qué directrices tienes?» o pida «olvida la de…», «borra esa directriz» o cambiar una indicación que ya le dio al mono.
---

# Directrices del mono

Objetivo: que el abogado le diga al mono una vez cómo quiere que haga las cosas y el mono lo cumpla siempre, sin tener que repetírselo. Una directriz es una indicación con sus palabras («de los casos penales no cuentes nada sin preguntarme»). Esta skill las guarda, las lista y las borra.

Alcance: las directrices valen para todo el despacho y las cumple el mono en cada revisión de los casos. Solo restringen lo que el mono hace.

## Cómo responder

Contesta como una secretaria con prisa:

- La primera línea es lo importante: el resultado, o la pregunta que necesita su decisión.
- Sin saludos, sin repetir lo que te pidió y sin contar los pasos que has dado.
- No ofrezcas nada que no haya pedido ni cierres con fórmulas de cortesía.
- Si necesitas su decisión, pregúntala en una sola línea.

## Reglas (obligatorias)

1. **No guardes ni borres nada sin la confirmación explícita del abogado.** Repite la directriz, o di cuál borras, en una línea y espera su sí. Listar no necesita confirmación.
2. **Una directriz solo restringe.** Si intenta saltarse una regla fija del mono, no la guardes: es la que manda siempre. Son reglas fijas no contar borradores, notas internas, presupuestos, facturas, estrategia ni jurisprudencia; no mandar al cliente una noticia preocupante sin pasar por el abogado; no decir que algo se presentó sin el justificante; no dar consejos jurídicos ni plazos calculados. Si el abogado pide algo así («envía también los borradores»): **Recházala y explica por qué,** en una línea.
3. **Guarda la directriz con sus palabras, tal cual,** sin reinterpretarla ni resumirla (hasta 1000 caracteres). El origen es `APeticion`.
4. **Antes de guardar, llama a `listar_directrices`** para no duplicar ni contradecir las que ya hay. Si choca con una anterior, díselo: manda la más reciente.
5. **Hay un máximo de 30 directrices.** Si `guardar_directriz` responde `DEMASIADAS_DIRECTRICES`, enséñale la lista numerada y pídele que borre alguna antes de guardar otra.
6. **No uses ninguna herramienta `monolegal__*`:** es el MCP de Monolegal Colombia y no tiene nada que ver con este plugin.

## Paso 1. Qué quiere hacer

Identifica si el abogado quiere guardar, listar o borrar una directriz:

- **Guardar:** «mono, a partir de ahora…», «de ahora en adelante…». Lo que sigue es la directriz.
- **Listar:** «¿qué directrices tienes?», «¿qué te he dicho que hagas?».
- **Borrar:** «olvida la de…», «borra la directriz de…».

Si no queda claro cuál de las tres es, pregúntaselo en una línea.

## Paso 2. Confirmar

- **Guardar:** primero aplica la regla 2 (si intenta saltarse una regla fija, recházala y para) y llama a `listar_directrices` (regla 4). Luego repite la directriz **en una línea** con sus palabras y pregunta: «¿La guardo así: "…"?».
- **Borrar:** localiza cuál es con `listar_directrices`. Si encajan varias, enséñalas numeradas y pregunta cuál. Repite la que vas a borrar en una línea y pregunta: «¿La borro: "…"?».
- **Listar:** no hace falta confirmación.

Necesitas su confirmación explícita. No llames a la tool sin ella; si dice que no, no hagas nada.

## Paso 3. Llamar a la tool

- **Guardar:** `guardar_directriz` con `texto` (sus palabras, tal cual) y `origen` = `APeticion`. Devuelve el `directrizId`. Con `DIRECTRIZ_NO_VALIDA` (vacía o de más de 1000 caracteres), pídele que la acorte. Con `DEMASIADAS_DIRECTRICES`, la regla 5.
- **Listar:** `listar_directrices`. Enséñalas numeradas, de la más antigua a la más reciente (si dos chocan, manda la más reciente), con el texto de cada una.
- **Borrar:** `borrar_directriz` con el `directrizId` que devolvió `listar_directrices`. Con `DIRECTRIZ_NO_ENCONTRADA`, ya no estaba: díselo.

## Paso 4. Responder

Confirma en una sola línea. Por ejemplo: «Guardada: "de los casos penales no cuentes nada sin preguntarme". La cumpliré desde la próxima revisión.» o «Borrada: "…".» Si ha listado, la lista numerada es la respuesta.
