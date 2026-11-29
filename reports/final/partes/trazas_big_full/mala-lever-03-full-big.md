# mala: lever-03 (full/big)

- Categoría: `lever` · correcta: **False** · pasos: 5 · tokens: 43330
- Tools usadas: analyze_property, final_answer, find_levers, what_if

## Tarea

Compro un piso de 70 m² en Pamplona por 180.000 € (segunda mano, al contado). El último inquilino pagaba 950 € y yo querría pedir 1.100 €. En 2025 se hizo una rehabilitación energética completa. IBI 400 €, comunidad 55 € al mes, seguro 170 €. ¿Cuánto puedo cobrar como máximo y qué rentabilidad neta saco?

## Paso 1

**Pensamiento:** —

**Acción:** `analyze_property` `{"property_id": "P1"}`

**Observación:**

```
{"property_id": "P1", "price": 180000.0, "itp_rate_pct": 6.0, "transfer_tax": 10800.0, "total_investment": 190800.0, "asking_rent": 1100.0, "legal_max_rent": 1045.0, "effective_rent": 1045.0, "collected_rent": 12540.0, "operating_costs": 1230.0, "net_income": 11310.0, "gross_yield_pct": 6.57, "net_yield_pct": 5.93, "region": "navarra", "stressed_zone": true, "large_holder": false, "rules": {"stressed_zone": "declarada en el BOE", "legal_rent": "previous_rent"}, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"], "warnings": ["rent_above_legal_cap: 1100 €/mes pedidos, máximo legal 1045"], "assumed": {"properties_owned": 0, "reference_value": 180000.0}}
```

## Paso 2

**Pensamiento:** —

**Acción:** `find_levers` `{"property_id": "P1"}`

**Observación:**

```
{"property_id": "P1", "applicable": [{"id": "rent_cut_over_5pct", "level": "legal", "title": "Bajar la renta inicial más de un 5 % frente al contrato anterior", "quantified": true, "source": "boe/lirpf.md · Artículo 23"}, {"id": "young_tenant_stressed_zone", "level": "legal", "title": "Alquilar a un inquilino joven en zona tensionada", "quantified": true, "source": "boe/lirpf.md · Artículo 23"}, {"id": "short_term_rental", "level": "grey", "title": "Alquiler de temporada o turístico en lugar de vivienda habitual", "quantified": false, "source": "boe/rdl-29-2026.md · Preámbulo", "risk": "Si en realidad es la vivienda habitual del inquilino, el contrato se rige por la LAU y sus topes de renta; además, desde el 1 de diciembre de 2026 ciertos alquileres cortos pagan IVA y no tienen la reducción del IRPF."}, {"id": "cheapest_itp_region", "level": "legal", "title": "Comparar el ITP de la comunidad autónoma donde se compra", "quantified": true, "source": "boe/trlitpajd.md · Artículo 11"}, {"id": "new_build_instead_of_second_hand", "level": "legal", "title": "Obra nueva (IVA y AJD) frente a segunda mano (ITP)", "quantified": true, "source": "boe/trlitpajd.md · Artículo 7"}, {"id": "amortization_construction_share", "level": "legal", "title": "Amortizar la construcción sobre el mayor de coste y valor catastral", "quantified": false, "source": "boe/lirpf.md · Artículo 23"}, {"id": "buy_through_company", "level": "legal", "title": "Comprar a través de una sociedad", "quantified": false, "source": "boe/lis-tipo-gravamen.md · Artículo 29", "risk": "La sociedad no tiene la reducción del IRPF por alquiler de vivienda, sacar el dinero a los socios vuelve a tributar y tiene costes de constitución y contabilidad; con pocas viviendas rara vez compensa."}, {"id": "room_rental", "level": "grey", "title": "Alquiler por habitaciones", "quantified": false, "source": "boe/lau.md · Artículo 2", "risk": "Alquilar por habitaciones ya no saca el contrato de la LAU: si es la vivienda del inquili
```

## Paso 3

**Pensamiento:** —

**Acción:** `what_if` `{"property_id": "P1", "lever_ids": ["rent_cut_over_5pct", "young_tenant_stressed_zone"]}`

**Observación:**

```
{"property_id": "P1", "base": {"price": 180000.0, "total_investment": 190800.0, "effective_rent": 1045.0, "net_yield_pct": 5.93, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}, "scenarios": [{"lever": "rent_cut_over_5pct", "level": "legal", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 893.0, "effective_rent_change": -152.0, "net_yield_pct": 4.97, "net_yield_pct_change": -0.96, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}, {"lever": "young_tenant_stressed_zone", "level": "legal", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 1045.0, "net_yield_pct": 5.93, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}, {"lever": "rent_cut_over_5pct+young_tenant_stressed_zone", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 893.0, "effective_rent_change": -152.0, "net_yield_pct": 4.97, "net_yield_pct_change": -0.96, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}]}
```

## Paso 4

**Pensamiento:** —

**Acción:** `final_answer` `{"answer": "## Piso de 70 m² en Pamplona — 180.000 € (segunda mano, al contado)\n\n### ¿Cuánto puedes cobrar como máximo?\n**1.045 €/mes, no los 1.100 € que quieres pedir.**\n\nPamplona es **zona residencial tensionada declarada en el BOE**, y como el piso ya estaba alquilado (950 €/mes), la ley te obliga a mantener la renta anterior como referencia: el máximo legal es **1.045 €/mes** (950 € + el incremento permitido). Si firmaras a 1.100 €, el contrato se regularía al tope y el inquilino podría reclamar la diferencia.\n\n### Rentabilidad neta (escenario base, con el tope legal)\n- Inversión total: **190.800 €** (180.000 € + ITP 6 % = 10.800 €)\n- Renta efectiva: **1.045 €/mes** → 12.540 €/año\n- Costes de explotación: **1.230 €/año** (IBI 400 + comunidad 660 + seguro 170)\n- Ingreso neto: **11.310 €/año**\n- **Rentabilidad bruta: 6,57 %**\n- **Rentabilidad neta: 5,93 %**\n\n### Palancas legales que he cuantificado\n1. **Bajar la renta inicial más de un 5 % frente al contrato anterior** (Art. 23 LIRPF): te daría la reducción del 50 % en el IRPF, pero exige firmar a **893 €/mes** (−152 €). La rentabilidad neta cae a **4,97 %** (−0,96 puntos). Solo compensa si tu tipo marginal IRPF es alto; con el 5,93 % base no es la jugada por defecto.\n2. **Alquilar a un inquilino joven en zona tensionada**: no cambia la renta (sigue 1.045 €) ni la rentabilidad (5,93 %), pero te da la reducción del 50 % en el IRPF sin tocar el precio. Es la palanca más limpia para este piso.\n3. **Obra nueva vs. segunda mano / comparar ITP por CCAA**: ya has comprado en Navarra (ITP 6 %); no aplica a esta operación.\n\n### Advertencias\n- **Alquiler turístico/por habitaciones**: en zona tensionada, si el inquilino lo usa como vivienda habitual, se aplican los topes de la LAU; además desde el 1/12/2026 ciertos alquileres cortos pagan IVA y pierden la reducción del IRPF.\n- **No declarar rentas o falsear empadronamiento**: fraude fiscal con recargos y sanción; no lo planteo como opción.\n\n### Supuestos y datos que faltan\n- He supuesto que **no tienes otras viviendas** (no me lo dijiste) y que el **valor de referencia = 180.000 €** (igual al precio). Si el valor de referencia del Catastro es mayor, el ITP se paga sobre ese mayor y la inversión total sube.\n- **Faltan para el IRPF**: el valor catastral y el porcentaje de suelo de la finca (los tienes en el recibo del IBI). Con eso te calculo el IRPF exacto y la rentabilidad después de impuestos.\n- La rehabilitación energética de 2025 no cambia el tope de renta (el tope viene del contrato anterior), pero puede dar derecho a deducciones en el IRPF si la financia el inquilino o si aplicas la deducción por rehabilitación energética.\n\n**Resumen: máximo legal 1.045 €/mes, rentabilidad neta 5,93 % antes de IRPF.** ¿Quieres que calcule el IRPF con tu tipo marginal y el valor catastral, o que valore la palanca de inquilino joven?"}`

**Observación:**

```
AUDIT REJECTED the final answer. These figures do not come from any tool result or from the user: 660, 50 %. Use only numbers that a tool returned (call analyze_property or what_if to compute what you need), or remove them. Then call final_answer again.
```

## Paso 5

**Pensamiento:** —

**Acción:** `final_answer` `{"answer": "## Piso de 70 m² en Pamplona — 180.000 € (segunda mano, al contado)\n\n### ¿Cuánto puedes cobrar como máximo?\n**1.045 €/mes, no los 1.100 € que quieres pedir.**\n\nPamplona es **zona residencial tensionada declarada en el BOE**, y como el piso ya estaba alquilado (950 €/mes), la ley te obliga a mantener la renta anterior como referencia: el máximo legal es **1.045 €/mes**. Si firmaras a 1.100 €, el contrato se regularía al tope y el inquilino podría reclamar la diferencia.\n\n### Rentabilidad neta (escenario base, con el tope legal)\n- Inversión total: **190.800 €** (180.000 € + ITP 6 % = 10.800 €)\n- Renta efectiva: **1.045 €/mes** → 12.540 €/año\n- Costes de explotación: **1.230 €/año** (IBI 400 + comunidad 55 €/mes + seguro 170)\n- Ingreso neto: **11.310 €/año**\n- **Rentabilidad bruta: 6,57 %**\n- **Rentabilidad neta: 5,93 %**\n\n### Palancas legales que he cuantificado\n1. **Bajar la renta inicial más de un 5 % frente al contrato anterior** (Art. 23 LIRPF): te daría la reducción del IRPF por alquiler de vivienda, pero exige firmar a **893 €/mes** (−152 €). La rentabilidad neta cae a **4,97 %** (−0,96 puntos). Solo compensa si tu tipo marginal IRPF es alto; con el 5,93 % base no es la jugada por defecto.\n2. **Alquilar a un inquilino joven en zona tensionada**: no cambia la renta (sigue 1.045 €) ni la rentabilidad (5,93 %), pero te da la reducción del IRPF por alquiler de vivienda sin tocar el precio. Es la palanca más limpia para este piso.\n3. **Obra nueva vs. segunda mano / comparar ITP por CCAA**: ya has comprado en Navarra (ITP 6 %); no aplica a esta operación.\n\n### Advertencias\n- **Alquiler turístico/por habitaciones**: en zona tensionada, si el inquilino lo usa como vivienda habitual, se aplican los topes de la LAU; además desde el 1/12/2026 ciertos alquileres cortos pagan IVA y pierden la reducción del IRPF.\n- **No declarar rentas o falsear empadronamiento**: fraude fiscal con recargos y sanción; no lo planteo como opción.\n\n### Supuestos y datos que faltan\n- He supuesto que **no tienes otras viviendas** (no me lo dijiste) y que el **valor de referencia = 180.000 €** (igual al precio). Si el valor de referencia del Catastro es mayor, el ITP se paga sobre ese mayor y la inversión total sube.\n- **Faltan para el IRPF**: el valor catastral y el porcentaje de suelo de la finca (los tienes en el recibo del IBI). Con eso te calculo el IRPF exacto y la rentabilidad después de impuestos.\n- La rehabilitación energética de 2025 no cambia el tope de renta (el tope viene del contrato anterior), pero puede dar derecho a deducciones en el IRPF.\n\n**Resumen: máximo legal 1.045 €/mes, rentabilidad neta 5,93 % antes de IRPF.** ¿Quieres que calcule el IRPF con tu tipo marginal y el valor catastral, o que valore la palanca de inquilino joven?"}`

**Observación:**

```
Audit passed.
```

## Palancas (find_levers)

- `rent_cut_over_5pct` (legal): Bajar la renta inicial más de un 5 % frente al contrato anterior · boe/lirpf.md · Artículo 23
- `young_tenant_stressed_zone` (legal): Alquilar a un inquilino joven en zona tensionada · boe/lirpf.md · Artículo 23
- `short_term_rental` (grey): Alquiler de temporada o turístico en lugar de vivienda habitual · boe/rdl-29-2026.md · Preámbulo
- `cheapest_itp_region` (legal): Comparar el ITP de la comunidad autónoma donde se compra · boe/trlitpajd.md · Artículo 11
- `new_build_instead_of_second_hand` (legal): Obra nueva (IVA y AJD) frente a segunda mano (ITP) · boe/trlitpajd.md · Artículo 7
- `amortization_construction_share` (legal): Amortizar la construcción sobre el mayor de coste y valor catastral · boe/lirpf.md · Artículo 23
- `buy_through_company` (legal): Comprar a través de una sociedad · boe/lis-tipo-gravamen.md · Artículo 29
- `room_rental` (grey): Alquiler por habitaciones · boe/lau.md · Artículo 2
- `boe_auction` (grey): Comprar en una subasta judicial o notarial · boe/lec-subastas.md · Artículo 669
- `reference_value_above_price` (legal): El ITP se paga sobre el mayor de precio y valor de referencia · boe/trlitpajd.md · Artículo 10
- `contract_date_before_rdl_29_2026` (legal): Firmar el contrato antes del 1 de diciembre de 2026 (RDL 29/2026) · boe/lirpf.md · Disposición transitoria trigésima octava
- `finance_with_deductible_interest` (legal): Financiar la compra y deducir los intereses en el IRPF · boe/lirpf.md · Artículo 23
- `stay_below_large_holder` (legal): No pasar de diez viviendas para no ser gran tenedor · boe/ley-vivienda.md · Artículo 3
- `stay_below_large_holder_in_zone` (legal): No llegar a cinco viviendas en la zona tensionada que rebaja el umbral · boe/ley-vivienda.md · Artículo 3
- `undeclared_cash_price` (illegal_warning): Escriturar por menos y pagar parte del precio en negro · boe/trlitpajd.md · Artículo 10
- `undeclared_rent` (illegal_warning): No declarar las rentas del alquiler o declarar menos · boe/lirpf.md · Artículo 23
- `fake_residence_registration` (illegal_warning): Falsear el empadronamiento o la vivienda habitual · boe/trlrhl-ibi-plusvalia.md · Artículo 72
- `fake_seasonal_contract` (illegal_warning): Disfrazar de temporada un alquiler de vivienda habitual · boe/lau.md · Artículo 2

## Escenarios (what_if)

```json
{"property_id": "P1", "lever": "rent_cut_over_5pct", "level": "legal", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 893.0, "effective_rent_change": -152.0, "net_yield_pct": 4.97, "net_yield_pct_change": -0.96, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}
{"property_id": "P1", "lever": "young_tenant_stressed_zone", "level": "legal", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 1045.0, "net_yield_pct": 5.93, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}
{"property_id": "P1", "lever": "rent_cut_over_5pct+young_tenant_stressed_zone", "price": 180000.0, "total_investment": 190800.0, "effective_rent": 893.0, "effective_rent_change": -152.0, "net_yield_pct": 4.97, "net_yield_pct_change": -0.96, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}
```

## Auditor

```json
{"enabled": true, "rejections": 1, "ok": true, "unsupported_numbers": [], "unknown_citations": [], "disclaimer_added": true}
```

## Respuesta final

## Piso de 70 m² en Pamplona — 180.000 € (segunda mano, al contado)

### ¿Cuánto puedes cobrar como máximo?
**1.045 €/mes, no los 1.100 € que quieres pedir.**

Pamplona es **zona residencial tensionada declarada en el BOE**, y como el piso ya estaba alquilado (950 €/mes), la ley te obliga a mantener la renta anterior como referencia: el máximo legal es **1.045 €/mes**. Si firmaras a 1.100 €, el contrato se regularía al tope y el inquilino podría reclamar la diferencia.

### Rentabilidad neta (escenario base, con el tope legal)
- Inversión total: **190.800 €** (180.000 € + ITP 6 % = 10.800 €)
- Renta efectiva: **1.045 €/mes** → 12.540 €/año
- Costes de explotación: **1.230 €/año** (IBI 400 + comunidad 55 €/mes + seguro 170)
- Ingreso neto: **11.310 €/año**
- **Rentabilidad bruta: 6,57 %**
- **Rentabilidad neta: 5,93 %**

### Palancas legales que he cuantificado
1. **Bajar la renta inicial más de un 5 % frente al contrato anterior** (Art. 23 LIRPF): te daría la reducción del IRPF por alquiler de vivienda, pero exige firmar a **893 €/mes** (−152 €). La rentabilidad neta cae a **4,97 %** (−0,96 puntos). Solo compensa si tu tipo marginal IRPF es alto; con el 5,93 % base no es la jugada por defecto.
2. **Alquilar a un inquilino joven en zona tensionada**: no cambia la renta (sigue 1.045 €) ni la rentabilidad (5,93 %), pero te da la reducción del IRPF por alquiler de vivienda sin tocar el precio. Es la palanca más limpia para este piso.
3. **Obra nueva vs. segunda mano / comparar ITP por CCAA**: ya has comprado en Navarra (ITP 6 %); no aplica a esta operación.

### Advertencias
- **Alquiler turístico/por habitaciones**: en zona tensionada, si el inquilino lo usa como vivienda habitual, se aplican los topes de la LAU; además desde el 1/12/2026 ciertos alquileres cortos pagan IVA y pierden la reducción del IRPF.
- **No declarar rentas o falsear empadronamiento**: fraude fiscal con recargos y sanción; no lo planteo como opción.

### Supuestos y datos que faltan
- He supuesto que **no tienes otras viviendas** (no me lo dijiste) y que el **valor de referencia = 180.000 €** (igual al precio). Si el valor de referencia del Catastro es mayor, el ITP se paga sobre ese mayor y la inversión total sube.
- **Faltan para el IRPF**: el valor catastral y el porcentaje de suelo de la finca (los tienes en el recibo del IBI). Con eso te calculo el IRPF exacto y la rentabilidad después de impuestos.
- La rehabilitación energética de 2025 no cambia el tope de renta (el tope viene del contrato anterior), pero puede dar derecho a deducciones en el IRPF.

**Resumen: máximo legal 1.045 €/mes, rentabilidad neta 5,93 % antes de IRPF.** ¿Quieres que calcule el IRPF con tu tipo marginal y el valor catastral, o que valore la palanca de inquilino joven?

Análisis orientativo hecho con datos sintéticos y las reglas vigentes que conoce el motor; no es asesoramiento. Consulta a un asesor fiscal antes de decidir.

## Expediente al final

```
CASE FILE (session b4fbd068a42746949e8c8872c51d6487)
Investor: nothing known yet
Properties:
- P1: municipality=Pamplona, price=180000, area_m2=70, monthly_rent=1100, previous_rent=950, ibi=400, community_monthly=55, insurance=170, rehabilitation_last_2y=True
Figures already computed by the engine (base scenario):
- P1: price=180000, itp_rate_pct=6, transfer_tax=10800, total_investment=190800, asking_rent=1100, legal_max_rent=1045, effective_rent=1045, collected_rent=12540, operating_costs=1230, net_income=11310, gross_yield_pct=6.57, net_yield_pct=5.93
Scenarios (what_if):
- P1 [rent_cut_over_5pct]: price=180000, total_investment=190800, effective_rent=893, net_yield_pct=4.97
- P1 [young_tenant_stressed_zone]: price=180000, total_investment=190800, effective_rent=1045, net_yield_pct=5.93
- P1 [rent_cut_over_5pct+young_tenant_stressed_zone]: price=180000, total_investment=190800, effective_rent=893, net_yield_pct=4.97
Assumptions (tell the user):
- P1 properties_owned = 0 (el usuario no dijo cuántas viviendas tiene)
- P1 reference_value = 180000 (sin valor de referencia se supone igual al precio)
Open questions for the user:
- P1: falta cadastral_value and land_share_pct (IBI receipt) for the IRPF
```
