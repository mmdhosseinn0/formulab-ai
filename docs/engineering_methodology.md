# Engineering methodology — High-Protein Yogurt MVP

All inputs and results are **wet-basis mass percent** (kg per 100 kg). The only batch mass unit is kg. This is an as-mixed calculation, with no assumed processing losses, water addition, evaporation, fermentation effect or yield change. Each catalog price is in one common workspace currency unit (CU/kg); no exchange rate or market-price assumptions are built in.

Ingredient validation: every component is finite and within 0–100%; direct proximate closure is `protein + fat + moisture + ash + carbohydrate = 100%` within **0.10 percentage points** (rounding allowance, not analytical uncertainty). With `by_difference`, carbohydrate is `100 − protein − fat − moisture − ash`; a negative result is rejected and any provided value must agree within the same allowance. Declared solids must agree with both `100 − moisture` and `protein + fat + ash + carbohydrate` within 0.10 pp. For calculations the complementary value `100 − moisture` is canonical; declared solids remains available for audit. All material usage bounds are on wet-basis recipe inclusion, not analytical composition. Entered local bounds must be inside the inherited catalog range.

The engine uses floating-point inputs and `math.fsum` without intermediate rounding. For ingredient inclusion `xᵢ` in percent and requested batch size `B` kg:

- Mass of ingredient: `mᵢ = B × (xᵢ / 100)`.
- Batch closure: `Σ xᵢ = 100%` (±10⁻⁶ percentage points, with a tiny floating-point boundary guard) and `Σ mᵢ ≈ B` (relative tolerance 10⁻⁸, allowing for accepted percentage rounding and floating-point arithmetic). The blend is not normalized silently.
- Component mass: `Mⱼ = Σ mᵢ × (cᵢⱼ / 100)`. Result percent: `100 × (Mⱼ / Σ mᵢ)`. Final moisture is `100 − solids`.
- Ingredient cost: `Σ mᵢ × unit_priceᵢ`; cost per kg uses actual total blend mass. This excludes labor, energy, shipping, waste and overhead.
- A lock preserves a captured reference percentage; changing it requires explicitly unlocking the row. A reference that differs from inclusion is invalid. Targets are inclusive ranges for protein, fat and total solids; misses are shown individually and do not prevent saving a balanced recipe. Bounds and locks are hard constraints. Inputs outside these or failing closure cannot be saved. User-supplied references are recorded but not evaluated as legal limits.

Independent hand check: 9 kg of Milk A (4% protein, 2% fat, 88% moisture, 1% ash, 5% carbohydrate, 12% solids; 1 CU/kg) plus 1 kg of Powder B (80% protein, 5% fat, 5% moisture, 5% ash, 5% carbohydrate, 95% solids; 8 CU/kg) gives 10 kg, 1.16 kg protein (11.6%), 0.23 kg fat (2.3%), 2.03 kg solids (20.3%), 79.7% moisture, and 17 CU (1.70 CU/kg).

DEMO DATA is illustrative and not a supplier specification, market price, validated target or recommended production blend. This is not approval of food safety, allergens, shelf life, labeling, or regulatory compliance. These require separate review and testing.
