# buena: screening-02 (full/rlm)

- Categoría: `screening` · correcta: **True** · pasos: 4 · tokens: 36538
- Tools usadas: find_levers, screen_properties, what_if

## Tarea

Te paso 15 pisos en CSV (segunda mano, compra al contado, sin vacíos ni otros gastos; la renta del contrato anterior solo la tengo de algunos):
id;municipio;precio;renta_pedida;renta_contrato_anterior;m2;ibi;comunidad_mes;seguro
P01;Madrid;265000;1150;;62;420;70;180
P02;Madrid;198000;980;;55;380;60;170
P03;Sevilla;142000;780;;70;310;45;160
P04;Sevilla;185000;820;;78;350;55;170
P05;Málaga;245000;1100;;65;400;65;180
P06;Murcia;98000;560;;72;260;35;150
P07;Santiago de Compostela;155000;950;720;68;330;50;165
P08;Santiago de Compostela;132000;760;780;60;300;40;160
P09;A Coruña;176000;1050;800;75;360;55;170
P10;A Coruña;149000;820;850;63;320;45;165
P11;Pamplona;189000;1080;1000;70;410;60;175
P12;Pamplona;225000;1150;900;82;450;70;180
P13;Santander;185000;780;;69;340;50;165
P14;Murcia;121000;690;;80;290;40;155
P15;Málaga;215000;1000;;58;370;60;170

Dame los tres mejores por rentabilidad neta legal, con su porcentaje, solo entre los que superan el 5 %.

## Paso 1

**Pensamiento:** —

**Acción:** `screen_properties` `{"min_net_yield_pct": 5, "require_legal_rent": true, "after_tax": false, "near_miss_pct": 0.5}`

**Observación:**

```
{"criteria": {"min_net_yield_pct": 5.0, "rent": "legal"}, "passed": [{"id": "P08", "price": 132000, "net_yield_pct": 5.74}, {"id": "P14", "price": 121000, "net_yield_pct": 5.64}, {"id": "P06", "price": 98000, "net_yield_pct": 5.58}, {"id": "P03", "price": 142000, "net_yield_pct": 5.5}, {"id": "P10", "price": 149000, "net_yield_pct": 5.48}, {"id": "P11", "price": 189000, "net_yield_pct": 5.34, "warnings": ["rent_above_legal_cap: 1080 €/mes pedidos, máximo legal 1000"]}], "rejected": [{"id": "P02", "price": 198000, "net_yield_pct": 5.0, "reason": "neto 5 % = 5 %"}, {"id": "P15", "price": 215000, "net_yield_pct": 4.67, "reason": "neto 4,67 % < 5 %"}, {"id": "P05", "price": 245000, "net_yield_pct": 4.52, "reason": "neto 4,52 % < 5 %"}, {"id": "P07", "price": 155000, "net_yield_pct": 4.51, "reason": "neto 4,51 % < 5 %; renta pedida 950 €/mes > tope legal 720"}, {"id": "P09", "price": 176000, "net_yield_pct": 4.42, "reason": "neto 4,42 % < 5 %; renta pedida 1.050 €/mes > tope legal 800"}, {"id": "P01", "price": 265000, "net_yield_pct": 4.4, "reason": "neto 4,4 % < 5 %"}, {"id": "P04", "price": 185000, "net_yield_pct": 4.37, "reason": "neto 4,37 % < 5 %"}, {"id": "P13", "price": 185000, "net_yield_pct": 4.09, "reason": "neto 4,09 % < 5 %"}, {"id": "P12", "price": 225000, "net_yield_pct": 3.91, "reason": "neto 3,91 % < 5 %; renta pedida 1.150 €/mes > tope legal 900"}], "near_miss": ["P02", "P15", "P05", "P07"], "next": "find_levers on the near_miss ids"}
```

## Paso 2

**Pensamiento:** —

**Acción:** `find_levers` `{"property_id": "P08"}`

**Observación:**

```
{"property_id": "P08", "applicable": [{"id": "rent_cut_over_5pct", "level": "legal", "title": "Bajar la renta inicial más de un 5 % frente al contrato anterior", "quantified": true, "source": "boe/lirpf.md · Artículo 23"}, {"id": "young_tenant_stressed_zone", "level": "legal", "title": "Alquilar a un inquilino joven en zona tensionada", "quantified": true, "source": "boe/lirpf.md · Artículo 23"}, {"id": "rehabilitation_before_contract", "level": "legal", "title": "Rehabilitar antes de firmar el contrato", "quantified": true, "source": "boe/lirpf.md · Artículo 23"}, {"id": "short_term_rental", "level": "grey", "title": "Alquiler de temporada o turístico en lugar de vivienda habitual", "quantified": false, "source": "boe/rdl-29-2026.md · Preámbulo", "risk": "Si en realidad es la vivienda habitual del inquilino, el contrato se rige por la LAU y sus topes de renta; además, desde el 1 de diciembre de 2026 ciertos alquileres cortos pagan IVA y no tienen la reducción del IRPF."}, {"id": "cheapest_itp_region", "level": "legal", "title": "Comparar el ITP de la comunidad autónoma donde se compra", "quantified": true, "source": "boe/trlitpajd.md · Artículo 11"}, {"id": "new_build_instead_of_second_hand", "level": "legal", "title": "Obra nueva (IVA y AJD) frente a segunda mano (ITP)", "quantified": true, "source": "boe/trlitpajd.md · Artículo 7"}, {"id": "ten_percent_rent_cap_exception", "level": "legal", "title": "Excepción del 10 % al tope de renta en zona tensionada", "quantified": true, "source": "boe/lau.md · Artículo 17"}, {"id": "amortization_construction_share", "level": "legal", "title": "Amortizar la construcción sobre el mayor de coste y valor catastral", "quantified": false, "source": "boe/lirpf.md · Artículo 23"}, {"id": "buy_through_company", "level": "legal", "title": "Comprar a través de una sociedad", "quantified": false, "source": "boe/lis-tipo-gravamen.md · Artículo 29", "risk": "La sociedad no tiene la reducción del IRPF por alquiler de vivienda, sacar el di
```

## Paso 3

**Pensamiento:** —

**Acción:** `what_if` `{"property_id": "P08", "lever_ids": ["rent_cut_over_5pct"], "overrides": {"monthly_rent": 1080}}`

**Observación:**

```
{"property_id": "P08", "base": {"price": 132000.0, "total_investment": 142560.0, "effective_rent": 760.0, "net_yield_pct": 5.74, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}, "scenarios": [{"lever": "rent_cut_over_5pct", "level": "legal", "price": 132000.0, "total_investment": 142560.0, "effective_rent": 733.2, "effective_rent_change": -26.8, "net_yield_pct": 5.51, "net_yield_pct_change": -0.23, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}, {"scenario": "if monthly_rent=1080", "price": 132000.0, "total_investment": 142560.0, "effective_rent": 780.0, "effective_rent_change": 20.0, "net_yield_pct": 5.91, "net_yield_pct_change": 0.17, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}]}
```

## Paso 4

**Pensamiento:** [sin final_answer: el texto se toma como respuesta] {"name": "final_answer", "arguments": {"answer": "Los tres mejores por rentabilidad neta legal, con su porcentaje, solo entre los que superan el 5 %, son: P08 (5.74 %), P14 (5.64 %) y P06 (5.58 %)."}}

**Observación:**

```
Audit passed.
```

## Palancas (find_levers)

- `rent_cut_over_5pct` (legal): Bajar la renta inicial más de un 5 % frente al contrato anterior · boe/lirpf.md · Artículo 23
- `young_tenant_stressed_zone` (legal): Alquilar a un inquilino joven en zona tensionada · boe/lirpf.md · Artículo 23
- `rehabilitation_before_contract` (legal): Rehabilitar antes de firmar el contrato · boe/lirpf.md · Artículo 23
- `short_term_rental` (grey): Alquiler de temporada o turístico en lugar de vivienda habitual · boe/rdl-29-2026.md · Preámbulo
- `cheapest_itp_region` (legal): Comparar el ITP de la comunidad autónoma donde se compra · boe/trlitpajd.md · Artículo 11
- `new_build_instead_of_second_hand` (legal): Obra nueva (IVA y AJD) frente a segunda mano (ITP) · boe/trlitpajd.md · Artículo 7
- `ten_percent_rent_cap_exception` (legal): Excepción del 10 % al tope de renta en zona tensionada · boe/lau.md · Artículo 17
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
{"property_id": "P08", "lever": "rent_cut_over_5pct", "level": "legal", "price": 132000.0, "total_investment": 142560.0, "effective_rent": 733.2, "effective_rent_change": -26.8, "net_yield_pct": 5.51, "net_yield_pct_change": -0.23, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}
{"property_id": "P08", "scenario": "if monthly_rent=1080", "price": 132000.0, "total_investment": 142560.0, "effective_rent": 780.0, "effective_rent_change": 20.0, "net_yield_pct": 5.91, "net_yield_pct_change": 0.17, "missing": ["cadastral_value and land_share_pct (IBI receipt) for the IRPF"]}
```

## Auditor

```json
{"enabled": true, "rejections": 0, "ok": true, "unsupported_numbers": [], "unknown_citations": [], "disclaimer_added": true}
```

## Respuesta final

{"name": "final_answer", "arguments": {"answer": "Los tres mejores por rentabilidad neta legal, con su porcentaje, solo entre los que superan el 5 %, son: P08 (5.74 %), P14 (5.64 %) y P06 (5.58 %)."}}

Análisis orientativo hecho con datos sintéticos y las reglas vigentes que conoce el motor; no es asesoramiento. Consulta a un asesor fiscal antes de decidir.

## Expediente al final

```
CASE FILE (session 7d4aa27dd78b451da75249a663d2b0ac)
Investor: nothing known yet
Properties:
- P01: municipality=Madrid, price=265000, area_m2=62, monthly_rent=1150, ibi=420, community_monthly=70, insurance=180
- P02: municipality=Madrid, price=198000, area_m2=55, monthly_rent=980, ibi=380, community_monthly=60, insurance=170
- P03: municipality=Sevilla, price=142000, area_m2=70, monthly_rent=780, ibi=310, community_monthly=45, insurance=160
- P04: municipality=Sevilla, price=185000, area_m2=78, monthly_rent=820, ibi=350, community_monthly=55, insurance=170
- P05: municipality=Málaga, price=245000, area_m2=65, monthly_rent=1100, ibi=400, community_monthly=65, insurance=180
- P06: municipality=Murcia, price=98000, area_m2=72, monthly_rent=560, ibi=260, community_monthly=35, insurance=150
- P07: municipality=Santiago de Compostela, price=155000, area_m2=68, monthly_rent=950, previous_rent=720, ibi=330, community_monthly=50, insurance=165
- P08: municipality=Santiago de Compostela, price=132000, area_m2=60, monthly_rent=760, previous_rent=780, ibi=300, community_monthly=40, insurance=160
- P09: municipality=A Coruña, price=176000, area_m2=75, monthly_rent=1050, previous_rent=800, ibi=360, community_monthly=55, insurance=170
- P10: municipality=A Coruña, price=149000, area_m2=63, monthly_rent=820, previous_rent=850, ibi=320, community_monthly=45, insurance=165
- P11: municipality=Pamplona, price=189000, area_m2=70, monthly_rent=1080, previous_rent=1000, ibi=410, community_monthly=60, insurance=175
- P12: municipality=Pamplona, price=225000, area_m2=82, monthly_rent=1150, previous_rent=900, ibi=450, community_monthly=70, insurance=180
- P13: municipality=Santander, price=185000, area_m2=69, monthly_rent=780, ibi=340, community_monthly=50, insurance=165
- P14: municipality=Murcia, price=121000, area_m2=80, monthly_rent=690, ibi=290, community_monthly=40, insurance=155
- P15: municipality=Málaga, price=215000, area_m2=58, monthly_rent=1000, ibi=370, community_monthly=60, insurance=170
Figures already computed by the engine (base scenario):
- P13: effective_rent=780, collected_rent=9360, operating_costs=1105, net_income=8255, gross_yield_pct=4.64, net_yield_pct=4.09
- P14: price=121000, itp_rate_pct=7.75, transfer_tax=9377.5, total_investment=130378, asking_rent=690, effective_rent=690, collected_rent=8280, operating_costs=925, net_income=7355, gross_yield_pct=6.35, net_yield_pct=5.64
- P15: price=215000, itp_rate_pct=7, transfer_tax=15050, total_investment=230050, asking_rent=1000, effective_rent=1000, collected_rent=12000, operating_costs=1260, net_income=10740, gross_yield_pct=5.22, net_yield_pct=4.67
- P08: price=132000, itp_rate_pct=8, transfer_tax=10560, total_investment=142560, asking_rent=760, legal_max_rent=760, effective_rent=760, collected_rent=9120, operating_costs=940, net_income=8180, gross_yield_pct=6.4, net_yield_pct=5.74
Scenarios (what_if):
- P08 [rent_cut_over_5pct]: price=132000, total_investment=142560, effective_rent=733.2, net_yield_pct=5.51
- P08 [if monthly_rent=1080]: price=132000, total_investment=142560, effective_rent=780, net_yield_pct=5.91
Assumptions (tell the user):
- properties_owned = 0 in P01, P02, P03, P04, P05, P06, P07, P08, P09, P10, P11, P12, P13, P14, P15 (el usuario no dijo cuántas viviendas tiene)
- reference_value: P01=265000, P02=198000, P03=142000, P04=185000, P05=245000, P06=98000, P07=155000, P08=132000, P09=176000, P10=149000, P11=189000, P12=225000, P13=185000, P14=121000, P15=215000 (sin valor de referencia se supone igual al precio)
```
