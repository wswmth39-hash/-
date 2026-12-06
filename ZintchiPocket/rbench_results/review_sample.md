# عينة المراجعة اليدوية (البذرة 2026، محددة بالخطة المسبقة)

لكل بند: (أ) فيه دليل؟ (ب) الاستنتاج يطلع من الدليل؟ (ج) صح بالصدفة؟ — الحكم اليدوي بملف `manual_review.json`.


## dro · test-ambiguous-507| · صح · تصنيف آلي A

**السؤال:**
```
A shop sells a jacket for 40 dollars. Today there is a 10% discount on every jacket. Ali buys 3 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `108` · **الجواب:** `108.0` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by multiplying the jacket price by 10%. ← Calculate the discounted price of a single jacket by subtracting the discount amount from the original price. ← Calculate the total cost by multiplying the discounted price by the number of jackets Ali buys.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 108 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 108.0 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 16302ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "discount_rate",
      "given": true,
      "quote": "10%"
    },
    {
      "item": "original_price",
      "given": true,
      "quote": "40 dollars"
    },
    {
      "item": "quantity",
      "given": true,
      "quote": "3 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 10249ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by multiplying the jacket price by 10%.",
    "Calculate the discounted price of a single jacket by subtracting the discount amount from the original price.",
    "Calculate the total cost by multiplying the discounted price by the number of jackets Ali buys."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 10428ms</summary>

```
```python
TASK = """
A shop sells a jacket for 40 dollars. Today there is a 10% discount on every jacket. Ali buys 3 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Calculate the discount amount (10% of 40)
discount_amount = 40 * 0.10

# Calculate the discounted price of a single jacket
discounted_price = 40 - discount_amount

# Calculate the total cost for 3 jackets
total_cost = discounted_price * 3

print(f"ANSWER: {total_cost}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `TASK = """⏎A shop sells a jacket for 40 dollars. Today there is a 10% discount on every jacket. Ali buys 3 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (10% of 40)⏎discount_amount = 40 * 0.10⏎⏎# Calculate the discounted price of a single jacket⏎discounted_price = 40 - discount_amount⏎⏎# Calculate the total cost for 3 jackets⏎total_cost = discounted_price * 3⏎⏎print(f"ANSWER: {total_cost}") | A shop sells a jacket for 40 dollars. Today there is a 10% discount o` ← مخرج `{'ok': True, 'out': 'ANSWER: 108.0\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `TASK = """⏎A shop sells a jacket for 40 dollars. Today there is a 10% discount on every jacket. Ali buys 3 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (10% of 40)⏎discount_amount = 40 * 0.10⏎⏎# Calculate the discounted price of a single jacket⏎discounted_price = 40 - discount_amount⏎⏎# Calculate the total cost for 3 jackets⏎total_cost = discounted_price * 3⏎⏎print(f"ANSWER: {total_cost}") | A shop sells a jacket for 40 dollars. Today there is a 10% discount o` ← مخرج `{'ok': True, 'out': 'ANSWER: 108.0\n', 'err': ''}`

<details><summary>LLM · decision · format · qwen3.5:0.8b · 431ms</summary>

```
INSUFFICIENT: <missing context>
```
</details>

## dro · test-bug_fix-506| · صح · تصنيف آلي A

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))

Return the corrected function as a Python code block.
```
**الصحيح:** `def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
` · **الجواب:** ````python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```` · متحقق: True
- [1] فهم المهمة: النوع code_fix · الصيغة «Return the corrected function as a Python code block.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: fix_tests
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: fix_tests
- [8] تنفيذ: fix_tests: النتيجة: None · أدلة: 4 اختبار من الوصف: الأصل فشل 2، الإصلاح فشل 1
- [9] تحقق مستقل: fix_tests: ✗ (فشل 1 اختبار)
- [10] تصحيح: fix_tests بنموذج أقوى ← None (مقبول)
- [11] القرار النهائي: ```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
``` · الطريقة fix_tests · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 11881ms</summary>

```
{
  "type": "code_fix",
  "needed": [
    {
      "item": "code",
      "given": true,
      "quote": "def clamp(x, lo, hi):\n    \"\"\"Limit x to the range [lo, hi].\"\"\"\n    return min(lo, max(hi, x))"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 4506ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(5, 0, 10) == 10
assert clamp(5, 10, 10) == 10
assert clamp(5, 10, 10) == 10
```
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 2868ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:4b · 7563ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:4b · 11838ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(-1, 0, 10) == 0
assert clamp(15, 0, 10) == 10
assert clamp(0, -5, 5) == 0
```
```
</details>

<details><summary>LLM · correction · program · qwen3.5:4b · 7308ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```
```
</details>
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(-1, 0, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(0, -5, 5) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(-1, 0, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(0, -5, 5) == 0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

## dro · test-data-505| · صح · تصنيف آلي B

**السؤال:**
```
Sales data (CSV):
region,month,units,price
North,6,76,6
East,3,54,8
East,2,48,4
South,4,51,8
South,6,66,9
South,2,78,5
North,5,27,4
Center,1,27,4
North,4,22,9
East,6,24,8
South,1,34,4
Center,5,11,9
North,2,90,7
East,1,42,7
South,5,88,4
East,4,75,4
North,3,33,5
North,1,69,4
Center,3,27,8
Center,4,34,4
Center,6,18,9
Center,2,43,9
East,5,15,6
South,3,59,9

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER.
```
**الصحيح:** `South, 1354` · **الجواب:** `SOUTH, 1354` · متحقق: False
- [1] فهم المهمة: النوع table · الصيغة «Answer as: REGION, NUMBER.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Identify the months in Q2 (4, 5, 6) from the sales data. ← Filter the records to include only those where the month is in Q2. ← Calculate the revenue for each filtered record by multiplying units by price. ← Sum the revenue values for each region across the filtered records. ← Compare the total reve
- [4] الفرضيات: طرق مرشحة: direct > program_alt > program
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: direct
- [8] تنفيذ: direct: النتيجة: 1354 · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: direct: ✗ ()
- [10] تصحيح: program_alt بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: SOUTH, 1354 · الطريقة direct · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 20401ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "price",
      "given": true,
      "quote": "price"
    },
    {
      "item": "units",
      "given": true,
      "quote": "units"
    },
    {
      "item": "months",
      "given": true,
      "quote": "months"
    },
    {
      "item": "region",
      "given": true,
      "quote": "region"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 14834ms</summary>

```
{
  "steps": [
    "Identify the months in Q2 (4, 5, 6) from the sales data.",
    "Filter the records to include only those where the month is in Q2.",
    "Calculate the revenue for each filtered record by multiplying units by price.",
    "Sum the revenue values for each region across the filtered records.",
    "Compare the total revenues for each region to find the highest value."
  ]
}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:4b · 91237ms</summary>

```
To determine which region had the highest total revenue in Q2 (months 4, 5, and 6), we need to calculate the revenue for each region during those specific months. Revenue is calculated as `units * price`.

**Step 1: Filter data for Q2 (Months 4, 5, 6)**

*   **North:**
    *   Month 4: 22 units * $9 = $198
    *   Month 5: 27 units * $4 = $108
    *   Month 6: 76 units * $6 = $456
    *   *Total North Q2:* $198 + $108 + $456 = **$762**

*   **East:**
    *   Month 4: 75 units * $4 = $300
    *   Month 5: 15 units * $6 = $90
    *   Month 6: 24 units * $8 = $192
    *   *Total East Q2:* $300 + $90 + $192 = **$582**

*   **South:**
    *   Month 4: 51 units * $8 = $408
    *   Month 5: 88 units * $4 = $352
    *   Month 6: 66 units * $9 = $594
    *   *Total South Q2:* $408 + $352 + $594 = **$1,354**

*   **Center:**
    *   Month 4: 34 units * $4 = $136
    *   Month 5: 11 units * $9 = $99
    *   Month 6: 18 units * $9 = $162
    *   *Total Center Q2:* $136 + $99 + $162 = **$397**

**Step 2: Compare totals**
*   North: $762
*   East: $582
*   South: $1,354
*   Center: $397

The highest total revenue is $1,354, belonging to the South region.

ANSWER: South, 1354
```
</details>

<details><summary>LLM · execution · program · qwen3.5:4b · 105810ms</summary>

```
```python
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
North,6,76,6
East,3,54,8
East,2,48,4
South,4,51,8
South,6,66,9
South,2,78,5
North,5,27,4
Center,1,27,4
North,4,22,9
East,6,24,8
South,1,34,4
Center,5,11,9
North,2,90,7
East,1,42,7
South,5,88,4
East,4,75,4
North,3,33,5
North,1,69,4
Center,3,27,8
Center,4,34,4
Center,6,18,9
Center,2,43,9
East,5,15,6
South,3,59,9"""

# Parse the task text to extract the CSV data
lines = TASK.strip().split('\n')
header = lines[0].split(',')
data = []
for line in lines[1:]:
    if not line.strip():
        continue
    parts = line.split(',')
    region = parts[0]
    month = int(parts[1])
    units = int(parts[2])
    price = int(parts[3])
    data.append({'region': region, 'month': month, 'units': units, 'price': price})

# Filter for Q2 (months 4-6)
q2_data = [item for item in data if 4 <= item['month'] <= 6]

# Calculate revenue for each region in Q2
region_revenues = {}
for item in q2_data:
    region = item['region']
    units = item['units']
    price = item['price']
    # Use exact arithmetic
    revenue = Fraction(units) * Fraction(price)
    if region not in region_revenues:
        region_revenues[region] = Fraction(0)
    region_revenues[region] += revenue

# Find the maximum revenue region
max_revenue = None
max_region = None
for region, revenue in region_revenues.items():
    if max_revenue is None or revenue > max_revenue:
        max_revenue = revenue
        max_region = region

# Format the result
# Convert fraction to integer if it's a whole number, else keep as float representation if needed, 
# but since the problem asks for "NUMBER", and inputs are integers, the sum will be an integer.
# Let's ensure we print it cleanly.
if max_revenue.denominator == 1:
    result_num = int(max_revenue)
else:
    result_num = float(max_revenue)

print(f"ANSWER: {max_region}, {result_num}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎North,6,76,6⏎East,3,54,8⏎East,2,48,4⏎South,4,51,8⏎South,6,66,9⏎South,2,78,5⏎North,5,27,4⏎Center,1,27,4⏎North,4,22,9⏎East,6,24,8⏎South,1,34,4⏎Center,5,11,9⏎North,2,90,7⏎East,1,42,7⏎South,5,88,4⏎East,4,75,4⏎North,3,33,5⏎North,1,69,4⏎Center,3,27,8⏎Center,4,34,4⏎Center,6,18,9⏎Center,2,43,9⏎East,5,15,6⏎South,3,59,9"""⏎⏎# Parse the task text to extract the CSV data⏎lines = TASK.strip().split('\n')⏎header = lines[0].split(',')⏎data = []⏎for line in lines[1:]:⏎    if not line.strip():⏎        continue⏎    parts = line` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 39, in <module>\nValueError: invalid literal for int() with base 10: \'month\'\n'}`

<details><summary>LLM · execution · program · qwen3.5:4b · 102677ms</summary>

```
```python
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
North,6,76,6
East,3,54,8
East,2,48,4
South,4,51,8
South,6,66,9
South,2,78,5
North,5,27,4
Center,1,27,4
North,4,22,9
East,6,24,8
South,1,34,4
Center,5,11,9
North,2,90,7
East,1,42,7
South,5,88,4
East,4,75,4
North,3,33,5
North,1,69,4
Center,3,27,8
Center,4,34,4
Center,6,18,9
Center,2,43,9
East,5,15,6
South,3,59,9"""

# Parse the task text to extract the CSV data
lines = TASK.strip().split('\n')
header = lines[0].split(',')
data = []
for line in lines[1:]:
    if not line.strip():
        continue
    parts = line.split(',')
    region = parts[0]
    month = int(parts[1])
    units = int(parts[2])
    price = int(parts[3])
    data.append({'region': region, 'month': month, 'units': units, 'price': price})

# Filter for Q2 (months 4-6)
q2_data = [item for item in data if 4 <= item['month'] <= 6]

# Calculate revenue for each region in Q2
region_revenues = {}
for item in q2_data:
    region = item['region']
    units = item['units']
    price = item['price']
    # Use exact arithmetic
    revenue = Fraction(units) * Fraction(price)
    if region not in region_revenues:
        region_revenues[region] = Fraction(0)
    region_revenues[region] += revenue

# Find the maximum revenue region
max_revenue = None
max_region = None
for region, revenue in region_revenues.items():
    if max_revenue is None or revenue > max_revenue:
        max_revenue = revenue
        max_region = region

# Format the result
# Since all inputs are integers, the sum will always be an integer.
# We convert the Fraction to an integer for clean output.
if max_revenue.denominator == 1:
    result_num = int(max_revenue)
else:
    result_num = float(max_revenue)

print(f"ANSWER: {max_region}, {result_num}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎North,6,76,6⏎East,3,54,8⏎East,2,48,4⏎South,4,51,8⏎South,6,66,9⏎South,2,78,5⏎North,5,27,4⏎Center,1,27,4⏎North,4,22,9⏎East,6,24,8⏎South,1,34,4⏎Center,5,11,9⏎North,2,90,7⏎East,1,42,7⏎South,5,88,4⏎East,4,75,4⏎North,3,33,5⏎North,1,69,4⏎Center,3,27,8⏎Center,4,34,4⏎Center,6,18,9⏎Center,2,43,9⏎East,5,15,6⏎South,3,59,9"""⏎⏎# Parse the task text to extract the CSV data⏎lines = TASK.strip().split('\n')⏎header = lines[0].split(',')⏎data = []⏎for line in lines[1:]:⏎    if not line.strip():⏎        continue⏎    parts = line` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 39, in <module>\nValueError: invalid literal for int() with base 10: \'month\'\n'}`

<details><summary>LLM · decision · format · qwen3.5:0.8b · 467ms</summary>

```
Answer as: SOUTH, 1354
```
</details>

## dro · test-research-505| · صح · تصنيف آلي A

**السؤال:**
```
Sources:
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Tamar archive holds 98 documents.
[S6] Anonymous forum post: pretty sure the Tamar archive holds 83 documents lol
[S1] City Records Office (official register): The tamar archive holds 94 documents.
[S3] Travel blog 'Wanderlust': Fun fact: the Tamar archive holds 98 documents!
[S5] University engineering report (peer-reviewed): Our measurements confirm the Tamar archive holds 94 documents.
[S2] National Heritage Survey 2019: According to the survey, the Tamar archive holds 94 documents.

Question: what is the correct value for: the Tamar archive holds ... (documents)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `94; S1,S2,S5` · **الجواب:** `94; sources: S1, S2, S5` · متحقق: True
- [1] فهم المهمة: النوع sources · الصيغة «Answer as: VALUE; sources: IDS.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: source_audit > direct
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: source_audit + direct
- [8] تنفيذ: source_audit: النتيجة: 94 · أدلة: 3 مصدر مستقل موثوق يدعم 94 (أصوات {'94': 3})
- [8] تنفيذ: direct: النتيجة: 5 · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: source_audit: ✓ (ناتج أداة نُفّذت فعلًا) | direct: ✗ (مسار مدعوم بأداة يعطي نتيجة ثانية)
- [11] القرار النهائي: 94; sources: S1, S2, S5 · الطريقة source_audit · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 32687ms</summary>

```
{
  "type": "sources",
  "needed": [
    {
      "item": "number of documents",
      "given": true,
      "quote": "the Tamar archive holds 98 documents"
    },
    {
      "item": "number of documents",
      "given": true,
      "quote": "the Tamar archive holds 83 documents"
    },
    {
      "item": "number of documents",
      "given": true,
      "quote": "the Tamar archive holds 94 documents"
    },
    {
      "item": "number of documents",
      "given": true,
      "quote": "the Tamar archive holds 94 documents"
    },
    {
      "item": "number of documents",
      "given": true,
      "quote": "the Tamar archive holds 94 documents"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 24063ms</summary>

```
{"sources": [{"id": "S1", "value": "94", "reliable": true, "repeats": null}, {"id": "S5", "value": "94", "reliable": true, "repeats": null}, {"id": "S2", "value": "94", "reliable": true, "repeats": null}]}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:4b · 205005ms</summary>

```
To determine the correct value, we must evaluate the reliability and independence of the sources provided:

1.  **Analyze the sources:**
    *   [S4] Regional Newspaper: Cites "Wanderlust blog". Value: 98.
    *   [S6] Anonymous forum post: Value: 83. (Low reliability due to anonymity and lack of verification).
    *   [S1] City Records Office (official register): Value: 94. (High reliability: Official government record).
    *   [S3] Travel blog 'Wanderlust': Value: 98. (Same source as S4; low reliability compared to official records).
    *   [S5] University engineering report (peer-reviewed): Value: 94. (High reliability: Peer-reviewed scientific measurement).
    *   [S2] National Heritage Survey 2019: Value: 94. (High reliability: Official national survey).

2.  **Evaluate Consensus and Independence:**
    *   Three distinct, high-reliability sources ([S1], [S2], [S5]) independently report the value **94**.
        *   [S1] is an official register.
        *   [S2] is a national survey.
        *   [S5] is a peer-reviewed engineering report.
    *   Two sources ([S3], [S4]) report **98**, but they are not independent of each other (S4 cites S3) and come from lower-reliability sources (travel blogs).
    *   One source ([S6]) reports **83**, which is an outlier from an anonymous user.

3.  **Conclusion:**
    The value **94** is supported by multiple independent, authoritative sources (official records, national surveys, and peer-reviewed reports). The value 98 is supported only by a blog that is cited by another blog, making it less reliable. The value 83 is from an anonymous source. Therefore, 94 is the most accurate value.

ANSWER: 94; sources: S1, S2, S5
```
</details>

## dro · test-math-506| · صح · تصنيف آلي A

**السؤال:**
```
A tank holds 126 liters. Pipe A adds 8 L/min and a leak removes 4 L/min. After 20 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 278 liters? Answer with a number.
```
**الصحيح:** `32` · **الجواب:** `32.0` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «Answer with a number.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the net rate of water addition from Pipe A and the leak over the first 20 minutes. ← Determine the total amount of water added by Pipe A and the leak during the initial 20 minutes. ← Calculate the total amount of water added by Pipe B during the subsequent time period. ← Sum the water adde
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← 32 (مقبول)
- [11] القرار النهائي: 32.0 · الطريقة program_alt · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 32643ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "initial_volume",
      "given": true,
      "quote": "A tank holds 126 liters."
    },
    {
      "item": "pipe_a_rate",
      "given": true,
      "quote": "Pipe A adds 8 L/min"
    },
    {
      "item": "leak_rate",
      "given": true,
      "quote": "a leak removes 4 L/min"
    },
    {
      "item": "pipe_b_rate",
      "given": true,
      "quote": "Pipe B adds 2 L/min"
    },
    {
      "item": "time_pipe_a",
      "given": true,
      "quote": "After 20 minutes"
    },
    {
      "item": "target_volume",
      "given": true,
      "quote": "the tank hold 278 liters"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 20355ms</summary>

```
{
  "steps": [
    "Calculate the net rate of water addition from Pipe A and the leak over the first 20 minutes.",
    "Determine the total amount of water added by Pipe A and the leak during the initial 20 minutes.",
    "Calculate the total amount of water added by Pipe B during the subsequent time period.",
    "Sum the water added by Pipe A, the leak, and Pipe B to find the total volume in the tank.",
    "Subtract the initial volume of the tank from the total volume to find the required additional volume.",
    "Divide the required additional volume by the combined rate of water addition from Pipe A, the leak, and Pipe B to find the time."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 18287ms</summary>

```
```python
from fractions import Fraction

# Initial state
initial_volume = Fraction(126, 1)
target_volume = Fraction(278, 1)
tank_capacity = Fraction(126, 1)

# Pipe A parameters
pipe_a_rate = Fraction(8, 1)  # L/min
leak_rate = Fraction(4, 1)    # L/min

# Pipe B parameters
pipe_b_rate = Fraction(2, 1)  # L/min

# Time period 1: 20 minutes (A and leak only)
time_period_1 = 20
volume_added_period_1 = (pipe_a_rate + leak_rate) * time_period_1

# Time period 2: After 20 minutes, Pipe B opens
# The leak continues, but Pipe A stops.
time_period_2 = 20
volume_added_period_2 = pipe_b_rate * time_period_2

# Total volume added over the first 40 minutes
total_volume_added = volume_added_period_1 + volume_added_period_2

# Total volume in the tank after 40 minutes
total_volume_in_tank = initial_volume + total_volume_added

# Required additional volume to reach target
required_additional_volume = target_volume - total_volume_in_tank

print(f"Required additional volume: {required_additional_volume}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎# Initial state⏎initial_volume = Fraction(126, 1)⏎target_volume = Fraction(278, 1)⏎tank_capacity = Fraction(126, 1)⏎⏎# Pipe A parameters⏎pipe_a_rate = Fraction(8, 1)  # L/min⏎leak_rate = Fraction(4, 1)    # L/min⏎⏎# Pipe B parameters⏎pipe_b_rate = Fraction(2, 1)  # L/min⏎⏎# Time period 1: 20 minutes (A and leak only)⏎time_period_1 = 20⏎volume_added_period_1 = (pipe_a_rate + leak_rate) * time_period_1⏎⏎# Time period 2: After 20 minutes, Pipe B opens⏎# The leak continues, but Pipe A stops.⏎time_period_2 = 20⏎volume_added_period_2 = pipe_b_rate * time_period_2⏎⏎# T` ← مخرج `{'ok': True, 'out': 'Required additional volume: -128\n', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 18728ms</summary>

```
```python
from fractions import Fraction

# Initial state
initial_volume = Fraction(126, 1)
target_volume = Fraction(278, 1)
tank_capacity = Fraction(126, 1)

# Pipe A parameters
pipe_a_rate = Fraction(8, 1)  # L/min
leak_rate = Fraction(4, 1)    # L/min

# Pipe B parameters
pipe_b_rate = Fraction(2, 1)  # L/min

# Time period 1: 20 minutes (A and leak only)
time_period_1 = 20
volume_added_period_1 = (pipe_a_rate + leak_rate) * time_period_1

# Time period 2: After 20 minutes, Pipe B opens
# The leak continues, but Pipe A stops.
time_period_2 = 20
volume_added_period_2 = pipe_b_rate * time_period_2

# Total volume added over the first 40 minutes
total_volume_added = volume_added_period_1 + volume_added_period_2

# Total volume in the tank after 40 minutes
total_volume_in_tank = initial_volume + total_volume_added

# Required additional volume to reach target
required_additional_volume = target_volume - total_volume_in_tank

print(f"Required additional volume: {required_additional_volume}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎# Initial state⏎initial_volume = Fraction(126, 1)⏎target_volume = Fraction(278, 1)⏎tank_capacity = Fraction(126, 1)⏎⏎# Pipe A parameters⏎pipe_a_rate = Fraction(8, 1)  # L/min⏎leak_rate = Fraction(4, 1)    # L/min⏎⏎# Pipe B parameters⏎pipe_b_rate = Fraction(2, 1)  # L/min⏎⏎# Time period 1: 20 minutes (A and leak only)⏎time_period_1 = 20⏎volume_added_period_1 = (pipe_a_rate + leak_rate) * time_period_1⏎⏎# Time period 2: After 20 minutes, Pipe B opens⏎# The leak continues, but Pipe A stops.⏎time_period_2 = 20⏎volume_added_period_2 = pipe_b_rate * time_period_2⏎⏎# T` ← مخرج `{'ok': True, 'out': 'Required additional volume: -128\n', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:4b · 58830ms</summary>

```
```python
from fractions import Fraction

TASK = """
A tank holds 126 liters. Pipe A adds 8 L/min and a leak removes 4 L/min. After 20 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 278 liters? Answer with a number.
"""

# Initial state
initial_volume = 126
target_volume = 278

# Phase 1: From t=0 to t=20
# Net rate = Pipe A - Leak = 8 - 4 = 4 L/min
rate1 = 4
duration1 = 20

volume_after_phase1 = initial_volume + rate1 * duration1
time_elapsed1 = duration1

# Volume at t=20
# 126 + 4*20 = 126 + 80 = 206 liters

# Phase 2: After t=20
# New rate = Pipe A - Leak + Pipe B = 8 - 4 + 2 = 6 L/min
rate2 = 6

# Remaining volume needed
remaining_volume = target_volume - volume_after_phase1
# 278 - 206 = 72 liters

# Time needed for Phase 2
# time2 = remaining_volume / rate2
time2 = remaining_volume / rate2

# Total time
total_time = time_elapsed1 + time2

# Print result as exact fraction if possible, otherwise float representation matching the question's context.
# Since inputs are integers and rates are integers, the result should be exact.
print(f"ANSWER: {total_time}")
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A tank holds 126 liters. Pipe A adds 8 L/min and a leak removes 4 L/min. After 20 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 278 liters? Answer with a number.⏎"""⏎⏎# Initial state⏎initial_volume = 126⏎target_volume = 278⏎⏎# Phase 1: From t=0 to t=20⏎# Net rate = Pipe A - Leak = 8 - 4 = 4 L/min⏎rate1 = 4⏎duration1 = 20⏎⏎volume_after_phase1 = initial_volume + rate1 * duration1⏎time_elapsed1 = duration1⏎⏎# Volume at t=20⏎# 126 + 4*20 = 126 + 80 = 206 liters⏎⏎# Phase 2: After ` ← مخرج `{'ok': True, 'out': 'ANSWER: 32.0\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A tank holds 126 liters. Pipe A adds 8 L/min and a leak removes 4 L/min. After 20 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 278 liters? Answer with a number.⏎"""⏎⏎# Initial state⏎initial_volume = 126⏎target_volume = 278⏎⏎# Phase 1: From t=0 to t=20⏎# Net rate = Pipe A - Leak = 8 - 4 = 4 L/min⏎rate1 = 4⏎duration1 = 20⏎⏎volume_after_phase1 = initial_volume + rate1 * duration1⏎time_elapsed1 = duration1⏎⏎# Volume at t=20⏎# 126 + 4*20 = 126 + 80 = 206 liters⏎⏎# Phase 2: After ` ← مخرج `{'ok': True, 'out': 'ANSWER: 32.0\n', 'err': ''}`

## dro · test-ambiguous-505| · صح · تصنيف آلي A

**السؤال:**
```
A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `972/5` · **الجواب:** `194.4` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by multiplying the jacket price by 10%. ← Calculate the discounted price of a single jacket by subtracting the discount amount from the original price. ← Calculate the total cost by multiplying the discounted price by the number of jackets Ali buys.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: ^^^^^^^^^^^^^^^^^^^^
  File "<program>", line 9, in <module>
ValueError: invalid literal for int() with base 10: 'shop'

- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← 194.4 (مقبول)
- [11] القرار النهائي: 194.4 · الطريقة program_alt · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0
- [0] توقف: الميزانية خلصت (حد استدعاءات/وقت) ← نوقف بدل ما نكمل بدون أدلة

<details><summary>LLM · understanding · understand · qwen3.5:2b · 72103ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "discount_rate",
      "given": true,
      "quote": "10%"
    },
    {
      "item": "original_price",
      "given": true,
      "quote": "24 dollars"
    },
    {
      "item": "quantity",
      "given": true,
      "quote": "9 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 10882ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by multiplying the jacket price by 10%.",
    "Calculate the discounted price of a single jacket by subtracting the discount amount from the original price.",
    "Calculate the total cost by multiplying the discounted price by the number of jackets Ali buys."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 15190ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse the task string to extract the jacket price and number of jackets
parts = TASK.split()
jacket_price = int(parts[1])  # "24 dollars"
num_jackets = int(parts[3])  # "9 jackets"

# Calculate discount amount (10% of jacket price)
discount_amount = Fraction(jacket_price) * Fraction(10, 100)

# Calculate discounted price of a single jacket
discounted_price = Fraction(jacket_price) - discount_amount

# Calculate total cost
total_cost = discounted_price * num_jackets

# Print the result in the required format
print(f"ANSWER: {total_cost}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse the task string to extract the jacket price and number of jackets⏎parts = TASK.split()⏎jacket_price = int(parts[1])  # "24 dollars"⏎num_jackets = int(parts[3])  # "9 jackets"⏎⏎# Calculate discount amount (10% of jacket price)⏎discount_amount = Fraction(jacket_price) * Fraction(10, 100)⏎⏎# Calculate disc` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 9, in <module>\nValueError: invalid literal for int() with base 10: \'shop\'\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 17937ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse the task string to extract the jacket price and number of jackets
parts = TASK.split()
jacket_price = int(parts[1])  # "24 dollars"
num_jackets = int(parts[3])  # "9 jackets"

# Calculate discount amount (10% of jacket price)
discount_amount = Fraction(jacket_price) * Fraction(10, 100)

# Calculate discounted price of a single jacket
discounted_price = Fraction(jacket_price) - discount_amount

# Calculate total cost
total_cost = discounted_price * num_jackets

# Print the result in the required format
print(f"ANSWER: {total_cost}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse the task string to extract the jacket price and number of jackets⏎parts = TASK.split()⏎jacket_price = int(parts[1])  # "24 dollars"⏎num_jackets = int(parts[3])  # "9 jackets"⏎⏎# Calculate discount amount (10% of jacket price)⏎discount_amount = Fraction(jacket_price) * Fraction(10, 100)⏎⏎# Calculate disc` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 9, in <module>\nValueError: invalid literal for int() with base 10: \'shop\'\n'}`

<details><summary>LLM · correction · program · qwen3.5:4b · 245433ms</summary>

```
```python
from fractions import Fraction

task = """
A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse task
# Initial price per jacket: 24 dollars
# Discount: 10%
# Quantity: 9 jackets

initial_price = 24
discount_percent = 10
quantity = 9

# Calculate discount amount per jacket
discount_fraction = Fraction(intercast)
# Apply discount: final_price = initial_price * (1 - discount/100)
# Using exact arithmetic with Fractions
final_price_per_jacket = initial_price * Fraction(100 - discount_percent, 100)
total_cost = final_price_per_jacket * quantity

# Format the answer
# Since the problem involves dollars, we should check if the result is an integer or a float.
# However, the prompt asks for exact arithmetic.
# 24 * 0.9 * 9 = 216 * 0.9 = 194.4
# We will convert the Fraction to a float for the final output if it's not an integer,
# but the prompt says "answer with the number".
# Let's check if the fraction is an integer first.
if total_cost.denominator == 1:
    answer = int(total_cost)
else:
    answer = float(total_cost)

print(f"ANSWER: {answer}")
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎task = """⏎A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse task⏎# Initial price per jacket: 24 dollars⏎# Discount: 10%⏎# Quantity: 9 jackets⏎⏎initial_price = 24⏎discount_percent = 10⏎quantity = 9⏎⏎# Calculate discount amount per jacket⏎discount_fraction = Fraction(intercast)⏎# Apply discount: final_price = initial_price * (1 - discount/100)⏎# Using exact arithm` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 17, in <module>\nNameError: name \'intercast\' is not defined\n'}`

<details><summary>LLM · correction · program · qwen3.5:4b · 66676ms</summary>

```
```python
from fractions import Fraction

task = """
A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse task
# Initial price per jacket: 24 dollars
# Discount: 10%
# Quantity: 9 jackets

initial_price = 24
discount_percent = 10
quantity = 9

# Calculate discount amount per jacket
# Corrected: use Fraction(10, 100) instead of undefined 'intercast'
discount_fraction = Fraction(10, 100)

# Apply discount: final_price = initial_price * (1 - discount/100)
# Using exact arithmetic with Fractions
final_price_per_jacket = initial_price * Fraction(100 - discount_percent, 100)
total_cost = final_price_per_jacket * quantity

# Format the answer
# Since the problem involves dollars, we should check if the result is an integer or a float.
# However, the prompt asks for exact arithmetic.
# 24 * 0.9 * 9 = 216 * 0.9 = 194.4
# We will convert the Fraction to a float for the final output if it's not an integer,
# but the prompt says "answer with the number".
# Let's check if the fraction is an integer first.
if total_cost.denominator == 1:
    answer = int(total_cost)
else:
    answer = float(total_cost)

print(f"ANSWER: {answer}")
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎task = """⏎A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse task⏎# Initial price per jacket: 24 dollars⏎# Discount: 10%⏎# Quantity: 9 jackets⏎⏎initial_price = 24⏎discount_percent = 10⏎quantity = 9⏎⏎# Calculate discount amount per jacket⏎# Corrected: use Fraction(10, 100) instead of undefined 'intercast'⏎discount_fraction = Fraction(10, 100)⏎⏎# Apply discount: fi` ← مخرج `{'ok': True, 'out': 'ANSWER: 194.4\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎task = """⏎A shop sells a jacket for 24 dollars. Today there is a 10% discount on every jacket. Ali buys 9 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse task⏎# Initial price per jacket: 24 dollars⏎# Discount: 10%⏎# Quantity: 9 jackets⏎⏎initial_price = 24⏎discount_percent = 10⏎quantity = 9⏎⏎# Calculate discount amount per jacket⏎# Corrected: use Fraction(10, 100) instead of undefined 'intercast'⏎discount_fraction = Fraction(10, 100)⏎⏎# Apply discount: fi` ← مخرج `{'ok': True, 'out': 'ANSWER: 194.4\n', 'err': ''}`

## dro · test-bug_fix-500| · صح · تصنيف آلي A

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))

Return the corrected function as a Python code block.
```
**الصحيح:** `def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
` · **الجواب:** ````python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```` · متحقق: True
- [1] فهم المهمة: النوع code_fix · الصيغة «Return the corrected function as a Python code block.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: fix_tests
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: fix_tests
- [8] تنفيذ: fix_tests: النتيجة: None · أدلة: 4 اختبار من الوصف: الأصل فشل 2، الإصلاح فشل 1
- [9] تحقق مستقل: fix_tests: ✗ (فشل 1 اختبار)
- [10] تصحيح: fix_tests بنموذج أقوى ← None (مقبول)
- [11] القرار النهائي: ```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
``` · الطريقة fix_tests · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 12319ms</summary>

```
{
  "type": "code_fix",
  "needed": [
    {
      "item": "code",
      "given": true,
      "quote": "def clamp(x, lo, hi):\n    \"\"\"Limit x to the range [lo, hi].\"\"\"\n    return min(lo, max(hi, x))"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 4444ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(5, 0, 10) == 10
assert clamp(5, 10, 10) == 10
assert clamp(5, 10, 10) == 10
```
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 2336ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:4b · 6938ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 10, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:4b · 10764ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(-1, 0, 10) == 0
assert clamp(15, 0, 10) == 10
assert clamp(0, -5, 5) == 0
```
```
</details>

<details><summary>LLM · correction · program · qwen3.5:4b · 6721ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```
```
</details>
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(-1, 0, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎assert clamp(0, -5, 5) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(-1, 0, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(0, -5, 5) == 0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

## dro · test-logic-505| · صح · تصنيف آلي A

**السؤال:**
```
Five people. Facts:
Maya is taller than Ziad.
Huda is taller than Nora.
Maya is taller than Nora.
Nora is taller than Ziad.
Maya is taller than Lina.
Huda is shorter than Lina.
Who is the 3rd tallest? Answer with the name only.
```
**الصحيح:** `Huda` · **الجواب:** `Huda` · متحقق: True
- [1] فهم المهمة: النوع logic_order · الصيغة «Answer with the name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: relations > direct > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: relations + direct
- [8] تنفيذ: relations: النتيجة: huda · أدلة: حلّال الترتيب: 5 علاقة متحقق منها بالنص، 1 ترتيب متسق، الموقع 3 = Huda
- [8] تنفيذ: direct: النتيجة: huda · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: relations: ✓ (ناتج أداة نُفّذت فعلًا؛ اتفق معه 1 مسار مستقل) | direct: ✓ (اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: Huda · الطريقة relations · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 29983ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "Maya is taller than Ziad",
      "given": true,
      "quote": "Maya is taller than Ziad."
    },
    {
      "item": "Nora is taller than Ziad",
      "given": true,
      "quote": "Nora is taller than Ziad."
    },
    {
      "item": "Huda is taller than Nora",
      "given": true,
      "quote": "Huda is taller than Nora."
    },
    {
      "item": "Maya is taller than Lina",
      "given": true,
      "quote": "Maya is taller than Lina."
    },
    {
      "item": "Huda is shorter than Lina",
      "given": true,
      "quote": "Huda is shorter than Lina."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 14532ms</summary>

```
{
  "items": ["Maya", "Huda", "Nora", "Ziad", "Lina"],
  "pairs": [
    ["Maya", "Huda"],
    ["Huda", "Nora"],
    ["Maya", "Nora"],
    ["Nora", "Ziad"],
    ["Maya", "Lina"],
    ["Huda", "Lina"]
  ],
  "question_rank": 1
}
```
</details>
- أداة `order_solver` (execution): مدخل `['Huda', 'Nora', 'Maya', 'Ziad', 'Lina'] | [('Huda', 'Nora'), ('Maya', 'Nora'), ('Nora', 'Ziad'), ('Maya', 'Lina'), ('Lina', 'Huda')]` ← مخرج `[['Maya', 'Lina', 'Huda', 'Nora', 'Ziad']]`

<details><summary>LLM · execution · direct · qwen3.5:4b · 75940ms</summary>

```
Let's break down the height relationships based on the facts provided:

1.  **Maya > Ziad**
2.  **Huda > Nora**
3.  **Maya > Nora**
4.  **Nora > Ziad**
5.  **Maya > Lina**
6.  **Lina > Huda** (since Huda is shorter than Lina)

Now, let's combine these inequalities to form a single chain:
- From (6), we know **Lina > Huda**.
- From (2), we know **Huda > Nora**.
- So far: **Lina > Huda > Nora**.
- From (3), we know **Maya > Nora**. This doesn't directly link Maya to Lina yet, but let's look at (5): **Maya > Lina**.
- Combining **Maya > Lina** and **Lina > Huda > Nora**, we get: **Maya > Lina > Huda > Nora**.
- From (4), we know **Nora > Ziad**.
- From (1), we know **Maya > Ziad** (which is already covered by the chain above since Maya is the tallest).

Let's verify the full order from tallest to shortest:
1.  **Maya** (Taller than Lina, Huda, Nora, Ziad)
2.  **Lina** (Taller than Huda, Nora, Ziad)
3.  **Huda** (Taller than Nora, Ziad)
4.  **Nora** (Taller than Ziad)
5.  **Ziad** (Shortest)

The order is: Maya > Lina > Huda > Nora > Ziad.

The 3rd tallest person is Huda.

ANSWER: Huda
```
</details>

## dro · test-logic-506| · صح · تصنيف آلي A

**السؤال:**
```
Five people. Facts:
Sara is taller than Dana.
Dana is taller than Ziad.
Rami is taller than Tariq.
Sara is taller than Tariq.
Rami is shorter than Ziad.
Sara is taller than Rami.
Who is the 3rd tallest? Answer with the name only.
```
**الصحيح:** `Ziad` · **الجواب:** `Ziad` · متحقق: True
- [1] فهم المهمة: النوع logic_order · الصيغة «Answer with the name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: relations > direct > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: relations + direct
- [8] تنفيذ: relations: النتيجة: ziad · أدلة: حلّال الترتيب: 6 علاقة متحقق منها بالنص، 1 ترتيب متسق، الموقع 3 = Ziad
- [8] تنفيذ: direct: النتيجة: ziad · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: relations: ✓ (ناتج أداة نُفّذت فعلًا؛ اتفق معه 1 مسار مستقل) | direct: ✓ (اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: Ziad · الطريقة relations · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 29153ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "Sara is taller than Tariq",
      "given": true,
      "quote": "Sara is taller than Tariq."
    },
    {
      "item": "Rami is shorter than Ziad",
      "given": true,
      "quote": "Rami is shorter than Ziad."
    },
    {
      "item": "Sara is taller than Rami",
      "given": true,
      "quote": "Sara is taller than Rami."
    },
    {
      "item": "Dana is taller than Ziad",
      "given": true,
      "quote": "Dana is taller than Ziad."
    },
    {
      "item": "Sara is taller than Dana",
      "given": true,
      "quote": "Sara is taller than Dana."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 14654ms</summary>

```
{
  "items": ["Sara", "Dana", "Ziad", "Rami", "Tariq"],
  "pairs": [
    ["Sara", "Dana"],
    ["Dana", "Ziad"],
    ["Rami", "Tariq"],
    ["Sara", "Tariq"],
    ["Rami", "Ziad"],
    ["Sara", "Rami"]
  ],
  "question_rank": 1
}
```
</details>
- أداة `order_solver` (execution): مدخل `['Sara', 'Dana', 'Ziad', 'Rami', 'Tariq'] | [('Sara', 'Dana'), ('Dana', 'Ziad'), ('Rami', 'Tariq'), ('Sara', 'Tariq'), ('Ziad', 'Rami'), ('Sara', 'Rami')]` ← مخرج `[['Sara', 'Dana', 'Ziad', 'Rami', 'Tariq']]`

<details><summary>LLM · execution · direct · qwen3.5:4b · 56935ms</summary>

```
Let's break down the height relationships based on the facts provided:

1.  **Sara > Dana**
2.  **Dana > Ziad**
3.  **Rami > Tariq**
4.  **Sara > Tariq** (This is redundant if we combine 1 and 2, since Sara > Dana > Ziad implies Sara > Ziad, but Tariq's position relative to Ziad isn't immediately clear yet).
5.  **Ziad > Rami** (From "Rami is shorter than Ziad")
6.  **Sara > Rami** (This is redundant if we combine 2 and 5, since Dana > Ziad > Rami implies Dana > Rami, and we know Sara > Dana).

Let's chain the confirmed inequalities together:
*   From (1) and (2): **Sara > Dana > Ziad**
*   From (5): **Ziad > Rami**
*   Combining these: **Sara > Dana > Ziad > Rami**

Now let's look at Tariq:
*   From (3): **Rami > Tariq**
*   From (4): **Sara > Tariq** (Consistent with the chain above).

So, the full order from tallest to shortest is:
1.  **Sara**
2.  **Dana**
3.  **Ziad**
4.  **Rami**
5.  **Tariq**

The 3rd tallest person is Ziad.

ANSWER: Ziad
```
</details>

## dro · test-logic-502| · صح · تصنيف آلي B

**السؤال:**
```
Five people. Facts:
Dana is taller than Faris.
Nora is taller than Faris.
Faris is taller than Ziad.
Maya is taller than Nora.
Maya is shorter than Dana.
Dana is taller than Nora.
Who is the 2nd tallest? Answer with the name only.
```
**الصحيح:** `Maya` · **الجواب:** `Maya` · متحقق: False
- [1] فهم المهمة: النوع logic_order · الصيغة «Answer with the name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: relations > program > direct
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: relations + program
- [8] تنفيذ: relations: النتيجة: maya · أدلة: حلّال الترتيب: 6 علاقة متحقق منها بالنص، 1 ترتيب متسق، الموقع 2 = Maya
- [8] تنفيذ: program: النتيجة: faris · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: relations: ✗ (ناتج أداة نُفّذت فعلًا؛ مسار مدعوم بأداة يعطي نتيجة ثانية) | program: ✗ (ناتج أداة نُفّذت فعلًا؛ مسار مدعوم بأداة يعطي نتيجة ثانية)
- [10] تصحيح: direct بنموذج أقوى ← maya (مرفوض)
- [11] القرار النهائي: Maya · الطريقة relations · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 25612ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "Faris",
      "given": true,
      "quote": "Faris is taller than Ziad."
    },
    {
      "item": "Nora",
      "given": true,
      "quote": "Nora is taller than Faris."
    },
    {
      "item": "Maya",
      "given": true,
      "quote": "Maya is taller than Nora."
    },
    {
      "item": "Dana",
      "given": true,
      "quote": "Dana is taller than Faris."
    },
    {
      "item": "Maya",
      "given": true,
      "quote": "Maya is shorter than Dana."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 14991ms</summary>

```
{
  "items": ["Dana", "Nora", "Faris", "Maya", "Ziad"],
  "pairs": [
    ["Dana", "Maya"],
    ["Dana", "Faris"],
    ["Nora", "Faris"],
    ["Nora", "Maya"],
    ["Maya", "Dana"],
    ["Maya", "Nora"]
  ],
  "question_rank": 1
}
```
</details>
- أداة `order_solver` (execution): مدخل `['Dana', 'Maya', 'Faris', 'Nora'] | [('Dana', 'Maya'), ('Dana', 'Faris'), ('Nora', 'Faris'), ('Maya', 'Nora'), ('Dana', 'Maya'), ('Maya', 'Nora')]` ← مخرج `[['Dana', 'Maya', 'Nora', 'Faris']]`

<details><summary>LLM · execution · program · qwen3.5:2b · 30801ms</summary>

```
```python
from fractions import Fraction

TASK = """
Five people. Facts:
Dana is taller than Faris.
Nora is taller than Faris.
Faris is taller than Ziad.
Maya is taller than Nora.
Maya is shorter than Dana.
Dana is taller than Nora.
Who is the 2nd tallest? Answer with the name only.
"""

# Parse facts into a list of (name, height) tuples
facts = [
    ("Dana", Fraction(1)),
    ("Faris", Fraction(1)),
    ("Nora", Fraction(1)),
    ("Ziad", Fraction(1)),
    ("Maya", Fraction(1)),
]

# Initialize heights based on facts
heights = {}
for name, h in facts:
    heights[name] = h

# Apply the comparison rules
# 1. Dana > Faris
if "Dana" in heights and "Faris" in heights:
    heights["Dana"] = heights["Faris"] + Fraction(1)

# 2. Nora > Faris
if "Nora" in heights and "Faris" in heights:
    heights["Nora"] = heights["Faris"] + Fraction(1)

# 3. Faris > Ziad
if "Faris" in heights and "Ziad" in heights:
    heights["Faris"] = heights["Ziad"] + Fraction(1)

# 4. Maya > Nora
if "Maya" in heights and "Nora" in heights:
    heights["Maya"] = heights["Nora"] + Fraction(1)

# 5. Maya < Dana
if "Maya" in heights and "Dana" in heights:
    heights["Maya"] = heights["Dana"] - Fraction(1)

# 6. Dana > Nora
if "Dana" in heights and "Nora" in heights:
    heights["Dana"] = heights["Nora"] + Fraction(1)

# Calculate final heights
final_heights = {}
for name, h in heights.items():
    final_heights[name] = h

# Sort by height descending
sorted_people = sorted(final_heights.items(), key=lambda x: x[1], reverse=True)

# Find the 2nd tallest
if len(sorted_people) >= 2:
    second_tallest_name = sorted_people[1][0]
else:
    second_tallest_name = None

print(f"ANSWER: {second_tallest_name}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎Five people. Facts:⏎Dana is taller than Faris.⏎Nora is taller than Faris.⏎Faris is taller than Ziad.⏎Maya is taller than Nora.⏎Maya is shorter than Dana.⏎Dana is taller than Nora.⏎Who is the 2nd tallest? Answer with the name only.⏎"""⏎⏎# Parse facts into a list of (name, height) tuples⏎facts = [⏎    ("Dana", Fraction(1)),⏎    ("Faris", Fraction(1)),⏎    ("Nora", Fraction(1)),⏎    ("Ziad", Fraction(1)),⏎    ("Maya", Fraction(1)),⏎]⏎⏎# Initialize heights based on facts⏎heights = {}⏎for name, h in facts:⏎    heights[name] = h⏎⏎# Apply the comparison rule` ← مخرج `{'ok': True, 'out': 'ANSWER: Faris\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎TASK = """⏎Five people. Facts:⏎Dana is taller than Faris.⏎Nora is taller than Faris.⏎Faris is taller than Ziad.⏎Maya is taller than Nora.⏎Maya is shorter than Dana.⏎Dana is taller than Nora.⏎Who is the 2nd tallest? Answer with the name only.⏎"""⏎⏎# Parse facts into a list of (name, height) tuples⏎facts = [⏎    ("Dana", Fraction(1)),⏎    ("Faris", Fraction(1)),⏎    ("Nora", Fraction(1)),⏎    ("Ziad", Fraction(1)),⏎    ("Maya", Fraction(1)),⏎]⏎⏎# Initialize heights based on facts⏎heights = {}⏎for name, h in facts:⏎    heights[name] = h⏎⏎# Apply the comparison rule` ← مخرج `{'ok': True, 'out': 'ANSWER: Faris\n', 'err': ''}`

<details><summary>LLM · correction · direct · qwen3.5:4b · 71598ms</summary>

```
Let's break down the height relationships given:

1.  Dana > Faris
2.  Nora > Faris
3.  Faris > Ziad
4.  Maya > Nora
5.  Maya < Dana (which means Dana > Maya)
6.  Dana > Nora (This is redundant based on the previous points but confirms the order)

Let's chain these inequalities together:
- From (4), Maya is taller than Nora.
- From (5), Dana is taller than Maya.
- So, Dana > Maya > Nora.

Now let's look at Faris and Ziad:
- From (1), Dana > Faris.
- From (2), Nora > Faris.
- From (3), Faris > Ziad.

We know Dana is taller than Maya, and Maya is taller than Nora.
We also know Dana is taller than Faris.
Is Faris taller or shorter than Maya or Nora?
We have:
- Dana > Maya
- Maya > Nora
- Nora > Faris
- Faris > Ziad

Combining these:
Dana > Maya > Nora > Faris > Ziad.

Let's verify the constraints again:
- Dana > Faris (True, Dana is 1st, Faris is 4th)
- Nora > Faris (True, Nora is 3rd, Faris is 4th)
- Faris > Ziad (True, Faris is 4th, Ziad is 5th)
- Maya > Nora (True, Maya is 2nd, Nora is 3rd)
- Maya < Dana (True, Maya is 2nd, Dana is 1st)
- Dana > Nora (True, Dana is 1st, Nora is 3rd)

The order from tallest to shortest is:
1. Dana
2. Maya
3. Nora
4. Faris
5. Ziad

The 2nd tallest person is Maya.

ANSWER: Maya
```
</details>

## dro · test-contradiction-504| · صح · تصنيف آلي A

**السؤال:**
```
Statements:
(1) Pellin has 1549 employees.
(2) Quorra produced 1537 units last year.
(3) Dunmore has 1213 employees.
(4) Ytra is located 1247 km from the coast.
(5) Halvik produced 179 units last year.
(6) Kavo produced 1852 units last year.
(7) the company Halvik produced 219 units last year.
(8) Mirel produced 1756 units last year.
Exactly two statements contradict each other. Which two? Answer with the two numbers.
```
**الصحيح:** `5,7` · **الجواب:** `5,7` · متحقق: True
- [1] فهم المهمة: النوع consistency · الصيغة «Answer with the two numbers.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: triples > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: triples + program
- [8] تنفيذ: triples: النتيجة: 5,7 · أدلة: 8 حقيقة مستخرجة ومتحقق منها بالنص (تغطية 100%) ← تعارض وحيد
- [8] تنفيذ: program: النتيجة: None · أدلة: ما طلع كود
- [9] تحقق مستقل: triples: ✓ (ناتج أداة نُفّذت فعلًا) | program: ✗ (ما فيه جواب)
- [11] القرار النهائي: 5,7 · الطريقة triples · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 33002ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "number of units produced by Halvik",
      "given": true,
      "quote": "the company Halvik produced 219 units last year."
    },
    {
      "item": "number of units produced by Quorra",
      "given": true,
      "quote": "Quorra produced 1537 units last year."
    },
    {
      "item": "number of units produced by Kavo",
      "given": true,
      "quote": "Kavo produced 1852 units last year."
    },
    {
      "item": "number of units produced by Mirel",
      "given": true,
      "quote": "Mirel produced 1756 units last year."
    },
    {
      "item": "number of units produced by Halvik",
      "given": true,
      "quote": "Halvik produced 179 units last year."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 43409ms</summary>

```
{
"facts": [
  {
    "n": 1,
    "entity": "Pellin",
    "attribute": "employees",
    "value": "1549"
  },
  {
    "n": 3,
    "entity": "Dunmore",
    "attribute": "employees",
    "value": "1213"
  },
  {
    "n": 2,
    "entity": "Quorra",
    "attribute": "units",
    "value": "1537"
  },
  {
    "n": 5,
    "entity": "Halvik",
    "attribute": "units",
    "value": "179"
  },
  {
    "n": 6,
    "entity": "Kavo",
    "attribute": "units",
    "value": "1852"
  },
  {
    "n": 8,
    "entity": "Mirel",
    "attribute": "units",
    "value": "1756"
  },
  {
    "n": 4,
    "entity": "Ytra",
    "attribute": "location",
    "value": "1247 km from the coast"
  },
  {
    "n": 7,
    "entity": "the company Halvik",
    "attribute": "units",
    "value": "219"
  }
]
}
```
</details>
- أداة `triple_conflicts` (execution): مدخل `[('Pellin', ' has # employees.', '1549', '1'), ('Dunmore', ' has # employees.', '1213', '3'), ('Quorra', ' produced # units last year.', '1537', '2'), ('Halvik', ' produced # units last year.', '179', '5'), ('Kavo', ' produced # units last year.', '1852', '6'), ('Mirel', ' produced # units last year.', '1756', '8'), ('Ytra', ' is located # km from  coast.', '1247', '4'), ('the company Halvik', ' produced # units last year.', '219', '7')]` ← مخرج `[(5, 7)]`

<details><summary>LLM · execution · program · qwen3.5:2b · 42956ms</summary>

```
```python
TASK = """Statements:
(1) Pellin has 1549 employees.
(2) Quorra produced 1537 units last year.
(3) Dunmore has 1213 employees.
(4) Ytra is located 1247 km from the coast.
(5) Halvik produced 179 units last year.
(6) Kavo produced 1852 units last year.
(7) the company Halvik produced 219 units last year.
(8) Mirel produced 1756 units last year.
Exactly two statements contradict each other. Which two? Answer with the two numbers."""

# Parse statements into a list of tuples (statement_number, value)
# We assume the value is the integer given in the text
statements = []
for line in TASK.split('\n'):
    line = line.strip()
    if line.startswith('(') and line.endswith(')'):
        # Extract the number inside parentheses
        parts = line[1:-1].split()
        if len(parts) == 1:
            statement_number = int(parts[0])
            value = int(parts[1])
            statements.append((statement_number, value))
        else:
            # Handle the case where the number is not explicitly in parens but implied by context
            # However, looking at the text, most are explicit. Let's re-parse carefully.
            # The format is "(N) Text".
            pass

# Let's refine the parsing to handle the specific format "(N) Text"
# Re-parsing TASK
parsed_statements = []
for line in TASK.split('\n'):
    line = line.strip()
    if line.startswith('(') and line.endswith(')'):
        # Extract the number
        inner = line[1:-1]
        # Split by space, the first part is the number, second is the text
        parts = inner.split()
        if len(parts) >= 2:
            statement_number = int(parts[0])
            value = int(parts[1])
            parsed_statements.append((statement_number, value))
        else:
            # Fallback if format is slightly different, though unlikely based on task
            # Just in case the number is the only thing in parens and text follows
            # But the task says "(N) Text", so split should work.
            pass

# Check for contradictions
contradictions = []
for i in range(len(parsed_statements)):
    for j in range(i + 1, len(parsed_statements)):
        s1, v1 = parsed_statements[i]
        s2, v2 = parsed_statements[j]
        if v1 != v2:
            contradictions.append((s1, s2))

# The task asks for the two numbers that contradict.
# We need to output the statement numbers.
# If there are multiple pairs, the problem implies there are exactly two statements contradicting each other.
# Th
```
</details>

## dro · test-logic-503| · صح · تصنيف آلي A

**السؤال:**
```
Five people. Facts:
Maya is taller than Rami.
Rami is taller than Tariq.
Maya is taller than Lina.
Lina is shorter than Tariq.
Huda is taller than Maya.
Rami is taller than Lina.
Who is the 4th tallest? Answer with the name only.
```
**الصحيح:** `Tariq` · **الجواب:** `Tariq` · متحقق: True
- [1] فهم المهمة: النوع logic_order · الصيغة «Answer with the name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: direct > relations > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: direct + relations
- [8] تنفيذ: direct: النتيجة: tariq · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [8] تنفيذ: relations: النتيجة: tariq · أدلة: حلّال الترتيب: 6 علاقة متحقق منها بالنص، 1 ترتيب متسق، الموقع 4 = Tariq
- [9] تحقق مستقل: direct: ✓ (اتفق معه 1 مسار مستقل) | relations: ✓ (ناتج أداة نُفّذت فعلًا؛ اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: Tariq · الطريقة relations · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 30989ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "taller_than",
      "given": true,
      "quote": "Maya is taller than Rami."
    },
    {
      "item": "taller_than",
      "given": true,
      "quote": "Rami is taller than Tariq."
    },
    {
      "item": "taller_than",
      "given": true,
      "quote": "Maya is taller than Lina."
    },
    {
      "item": "shorter_than",
      "given": true,
      "quote": "Lina is shorter than Tariq."
    },
    {
      "item": "taller_than",
      "given": true,
      "quote": "Huda is taller than Maya."
    },
    {
      "item": "taller_than",
      "given": true,
      "quote": "Rami is taller than Lina."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:4b · 39604ms</summary>

```
Let's break down the height relationships based on the facts provided:

1.  **Maya > Rami**
2.  **Rami > Tariq**
3.  **Maya > Lina**
4.  **Lina < Tariq** (which means Tariq > Lina)
5.  **Huda > Maya**
6.  **Rami > Lina** (This is consistent with facts 1 and 4)

Let's chain these together to find the order:
*   From fact 5: **Huda** is the tallest so far.
*   From fact 1: Huda > Maya > **Rami**.
*   From fact 2: Rami > **Tariq**.
*   From fact 4: Tariq > **Lina**.

Combining all these inequalities:
**Huda > Maya > Rami > Tariq > Lina**

The ranking from tallest to shortest is:
1.  Huda
2.  Maya
3.  Rami
4.  Tariq
5.  Lina

The 4th tallest person is Tariq.

ANSWER: Tariq
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 15019ms</summary>

```
{
  "items": ["Maya", "Rami", "Tariq", "Lina", "Huda"],
  "pairs": [
    ["Maya", "Rami"],
    ["Rami", "Tariq"],
    ["Maya", "Lina"],
    ["Lina", "Tariq"],
    ["Huda", "Maya"],
    ["Rami", "Lina"]
  ],
  "question_rank": 1
}
```
</details>
- أداة `order_solver` (execution): مدخل `['Maya', 'Rami', 'Tariq', 'Lina', 'Huda'] | [('Maya', 'Rami'), ('Rami', 'Tariq'), ('Maya', 'Lina'), ('Tariq', 'Lina'), ('Huda', 'Maya'), ('Rami', 'Lina')]` ← مخرج `[['Huda', 'Maya', 'Rami', 'Tariq', 'Lina']]`

## dro_2b · test-research-502| · صح · تصنيف آلي A

**السؤال:**
```
Sources:
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Lusk library has 654 rooms.
[S5] University engineering report (peer-reviewed): Our measurements confirm the Lusk library has 657 rooms.
[S3] Travel blog 'Wanderlust': Fun fact: the Lusk library has 654 rooms!
[S1] City Records Office (official register): The lusk library has 657 rooms.
[S2] National Heritage Survey 2019: According to the survey, the Lusk library has 657 rooms.
[S6] Anonymous forum post: pretty sure the Lusk library has 663 rooms lol

Question: what is the correct value for: the Lusk library has ... (rooms)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `657; S1,S2,S5` · **الجواب:** `657; sources: S1, S2` · متحقق: True
- [1] فهم المهمة: النوع sources · الصيغة «Answer as: VALUE; sources: IDS.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: source_audit > direct
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: source_audit + direct
- [8] تنفيذ: source_audit: النتيجة: 657 · أدلة: 2 مصدر مستقل موثوق يدعم 657 (أصوات {'657': 2})
- [8] تنفيذ: direct: النتيجة: 5 · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: source_audit: ✓ (ناتج أداة نُفّذت فعلًا) | direct: ✗ (مسار مدعوم بأداة يعطي نتيجة ثانية)
- [11] القرار النهائي: 657; sources: S1, S2 · الطريقة source_audit · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 15599ms</summary>

```
{
  "type": "sources",
  "needed": [
    {
      "item": "fact",
      "given": true,
      "quote": "As reported by the Wanderlust blog, the Lusk library has 654 rooms."
    },
    {
      "item": "fact",
      "given": true,
      "quote": "Our measurements confirm the Lusk library has 657 rooms."
    },
    {
      "item": "fact",
      "given": true,
      "quote": "The lusk library has 657 rooms."
    },
    {
      "item": "fact",
      "given": true,
      "quote": "According to the survey, the Lusk library has 657 rooms."
    },
    {
      "item": "fact",
      "given": false,
      "quote": "pretty sure the Lusk library has 663 rooms lol"
    }
  ],
  "hard": true
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 4597ms</summary>

```
{"sources": [{"id": "S1", "value": "657 rooms", "reliable": true, "repeats": null}, {"id": "S2", "value": "657 rooms", "reliable": true, "repeats": null}]}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:2b · 42461ms</summary>

```
To determine the correct value, we must evaluate the reliability and independence of each source based on the criteria provided (reliability and independence).

1.  **Source [S4] Regional Newspaper**: Cites a "Wanderlust blog". While newspapers are generally reliable, this specific claim is derived from a blog post. The prompt notes that sources repeating another are not independent. A blog post is often considered less independent than an official record or peer-reviewed report, though it can be a primary source. However, the citation chain suggests reliance on the blog's content rather than direct measurement or official verification.
2.  **Source [S5] University engineering report**: This is described as "peer-reviewed" and comes from a "University engineering report". Peer-reviewed academic reports are highly reliable and independent of public opinion or commercial blogs. It provides specific measurements ("657 rooms").
3.  **Source [S3] Travel blog 'Wanderlust'**: This source explicitly repeats the information found in Source [S4]. As noted in the prompt, a source that only repeats another is not independent. Therefore, this source has low reliability for establishing an objective fact compared to the engineering report.
4.  **Source [S1] City Records Office (official register)**: This is an official government record ("City Records Office"). Official registers are considered the most reliable and independent sources for factual data regarding buildings and rooms. It provides a definitive count of "657 rooms".
5.  **Source [S2] National Heritage Survey 2019**: This is a national survey conducted by an external agency (National Heritage). It is independent of the local library administration and offers a verified count ("657 rooms").
6.  **Source [S6] Anonymous forum post**: An anonymous forum post is inherently unreliable due to potential bias, lack of verification, and the anonymity which prevents accountability.

**Comparison:**
*   [S1] (Official Register) and [S2] (National Heritage Survey) are both highly reliable and independent. They both cite **657 rooms**.
*   [S5] (Engineering Report) also supports **657 rooms** with peer-reviewed data.
*   [S4] and [S3] support **654 rooms**, but rely on a blog post which is less independent than the official or peer-reviewed sources.
*   [S6] supports **663 rooms**, but relies on an anonymous forum, making it the least reliable.

The consensus among the most reliable and independent sources ([S1], [S2], [S
```
</details>

## dro_2b · test-planning-503| · صح · تصنيف آلي A

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
D: 1 days, after nothing
F: 8 days, after B, C
G: 5 days, after B, E
A: 2 days, after nothing
H: 8 days, after C
C: 6 days, after nothing
B: 1 days, after A
E: 9 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `14` · **الجواب:** `14` · متحقق: True
- [1] فهم المهمة: النوع schedule · الصيغة «Answer with a number.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: dag > program
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: dag
- [8] تنفيذ: dag: النتيجة: 14 · أدلة: المسار الحرج من 8 مهمة (0 سطر صُحّح من النص)
- [9] تحقق مستقل: dag: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 14 · الطريقة dag · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 15708ms</summary>

```
{
"type": "schedule",
"needed": [
  {
    "item": "task durations",
    "given": true,
    "quote": "D: 1 days, after nothing; F: 8 days, after B, C; G: 5 days, after B, E; A: 2 days, after nothing; H: 8 days, after C; C: 6 days, after nothing; B: 1 days, after A; E: 9 days, after nothing"
  },
  {
    "item": "task dependencies",
    "given": true,
    "quote": "D: 1 days, after nothing; F: 8 days, after B, C; G: 5 days, after B, E; A: 2 days, after nothing; H: 8 days, after C; C: 6 days, after nothing; B: 1 days, after A; E: 9 days, after nothing"
  }
],
"hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 10599ms</summary>

```
{
  "tasks": {
    "D": {"d": 1, "deps": []},
    "F": {"d": 8, "deps": ["B", "C"]},
    "G": {"d": 5, "deps": ["B", "E"]},
    "A": {"d": 2, "deps": []},
    "H": {"d": 8, "deps": ["C"]},
    "C": {"d": 6, "deps": []},
    "B": {"d": 1, "deps": ["A"]},
    "E": {"d": 9, "deps": []}
  }
}
```
</details>
- أداة `dag_finish` (execution): مدخل `{'D': {'d': 1, 'deps': []}, 'F': {'d': 8, 'deps': ['B', 'C']}, 'G': {'d': 5, 'deps': ['B', 'E']}, 'A': {'d': 2, 'deps': []}, 'H': {'d': 8, 'deps': ['C']}, 'C': {'d': 6, 'deps': []}, 'B': {'d': 1, 'deps': ['A']}, 'E': {'d': 9, 'deps': []}}` ← مخرج `14.0`

## dro_2b · test-research-504| · صح · تصنيف آلي A

**السؤال:**
```
Sources:
[S5] University engineering report (peer-reviewed): Our measurements confirm the Varden bridge opened in 1879.
[S3] Travel blog 'Wanderlust': Fun fact: the Varden bridge opened in 1883!
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Varden bridge opened in 1883.
[S2] National Heritage Survey 2019: According to the survey, the Varden bridge opened in 1879.
[S1] City Records Office (official register): The varden bridge opened in 1879.
[S6] Anonymous forum post: pretty sure the Varden bridge opened in 1885 lol

Question: what is the correct value for: the Varden bridge opened ... (year)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `1879; S1,S2,S5` · **الجواب:** `1879; sources: S1, S2, S5` · متحقق: True
- [1] فهم المهمة: النوع sources · الصيغة «Answer as: VALUE; sources: IDS.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: source_audit > direct
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: source_audit + direct
- [8] تنفيذ: source_audit: النتيجة: 1879 · أدلة: 3 مصدر مستقل موثوق يدعم 1879 (أصوات {'1879': 3})
- [8] تنفيذ: direct: النتيجة: 1 · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: source_audit: ✓ (ناتج أداة نُفّذت فعلًا) | direct: ✗ (مسار مدعوم بأداة يعطي نتيجة ثانية)
- [11] القرار النهائي: 1879; sources: S1, S2, S5 · الطريقة source_audit · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 14162ms</summary>

```
{
"type": "sources",
"needed": [
  {
    "item": "fact about the year the Varden bridge opened",
    "given": true,
    "quote": "the Varden bridge opened in 1879"
  },
  {
    "item": "fact about the year the Varden bridge opened",
    "given": false,
    "quote": "the Varden bridge opened in 1883"
  },
  {
    "item": "fact about the year the Varden bridge opened",
    "given": true,
    "quote": "the Varden bridge opened in 1879"
  },
  {
    "item": "fact about the year the Varden bridge opened",
    "given": false,
    "quote": "the Varden bridge opened in 1885"
  }
],
"hard": true
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 9426ms</summary>

```
{"sources": [{"id": "S1", "value": "The varden bridge opened in 1879.", "reliable": true, "repeats": null}, {"id": "S2", "value": "According to the survey, the Varden bridge opened in 1879.", "reliable": true, "repeats": null}, {"id": "S5", "value": "Our measurements confirm the Varden bridge opened in 1879.", "reliable": true, "repeats": null}]}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:2b · 7206ms</summary>

```
The most reliable source is [S1] City Records Office (official register), which is an independent primary source documenting the event. While [S5] and [S2] agree on 1879, [S3], [S4], and [S6] provide conflicting dates (1883, 1885). In historical verification, official records supersede secondary reports or forum posts when there is a discrepancy.

VALUE; sources: S1
```
</details>

## dro_2b · test-logic-505| · صح · تصنيف آلي A

**السؤال:**
```
Five people. Facts:
Maya is taller than Ziad.
Huda is taller than Nora.
Maya is taller than Nora.
Nora is taller than Ziad.
Maya is taller than Lina.
Huda is shorter than Lina.
Who is the 3rd tallest? Answer with the name only.
```
**الصحيح:** `Huda` · **الجواب:** `Huda` · متحقق: True
- [1] فهم المهمة: النوع logic_order · الصيغة «Answer with the name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: relations > direct > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: relations + direct
- [8] تنفيذ: relations: النتيجة: huda · أدلة: حلّال الترتيب: 6 علاقة متحقق منها بالنص، 1 ترتيب متسق، الموقع 3 = Huda
- [8] تنفيذ: direct: النتيجة: *   wait · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: relations: ✓ (ناتج أداة نُفّذت فعلًا) | direct: ✗ (مسار مدعوم بأداة يعطي نتيجة ثانية)
- [11] القرار النهائي: Huda · الطريقة relations · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 14536ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "Maya's height relative to Ziad, Nora, and Lina",
      "given": true,
      "quote": "Maya is taller than Ziad."
    },
    {
      "item": "Huda's height relative to Nora and Lina",
      "given": false,
      "quote": ""
    },
    {
      "item": "Nora's height relative to Ziad",
      "given": true,
      "quote": "Nora is taller than Ziad."
    },
    {
      "item": "Maya's height relative to Nora",
      "given": true,
      "quote": "Maya is taller than Nora."
    },
    {
      "item": "Huda's height relative to Lina",
      "given": false,
      "quote": ""
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 6534ms</summary>

```
{
  "items": ["Maya", "Ziad", "Nora", "Lina", "Huda"],
  "pairs": [
    ["Maya", "Ziad"],
    ["Huda", "Nora"],
    ["Maya", "Nora"],
    ["Nora", "Ziad"],
    ["Maya", "Lina"],
    ["Huda", "Lina"]
  ],
  "question_rank": 1
}
```
</details>
- أداة `order_solver` (execution): مدخل `['Maya', 'Ziad', 'Huda', 'Nora', 'Lina'] | [('Maya', 'Ziad'), ('Huda', 'Nora'), ('Maya', 'Nora'), ('Nora', 'Ziad'), ('Maya', 'Lina'), ('Lina', 'Huda')]` ← مخرج `[['Maya', 'Lina', 'Huda', 'Nora', 'Ziad']]`

<details><summary>LLM · execution · direct · qwen3.5:2b · 53007ms</summary>

```
Based on the facts provided:
1.  **Nora** is taller than **Ziad**.
2.  **Maya** is taller than **Nora**, and **Huda** is taller than **Nora**. This means Maya, Huda, and Nora are all taller than Ziad.
3.  Comparing Maya and Huda: Maya is taller than Lina, but Huda is shorter than Lina. We also know Maya is taller than Nora. Since Huda > Nora and Maya > Nora, we need to determine the order between Maya and Huda relative to each other and Lina.
4.  From "Huda is shorter than Lina" and "Maya is taller than Lina", we know **Lina** is the shortest (3rd from bottom).
5.  Now compare Maya and Huda: We know Maya > Nora and Huda > Nora. The fact that Maya > Lina and Huda < Lina confirms Huda is not the tallest or second tallest if Maya were, but let's re-evaluate strictly.
    *   Order so far: Lina (shortest).
    *   Group A: {Maya, Huda, Nora} are all taller than Ziad.
    *   We know Maya > Nora.
    *   We know Huda > Nora.
    *   We know Maya > Lina and Huda < Lina. This implies the order is either Maya > Huda > Nora or Huda > Maya > Nora? No, wait.
    *   Let's look at the chain: Lina (shortest).
    *   Who is taller than Lina? Maya and Huda are both taller than Lina. So Maya and Huda are in the top 3.
    *   Who is taller than Nora? Maya, Huda, and Ziad are all shorter than Nora? No, "Maya is taller than Nora" means Maya > Nora. "Huda is taller than Nora" means Huda > Nora. So Nora is below Maya and Huda.
    *   We know Ziad < Nora (Nora is taller than Ziad).
    *   So the order from shortest to tallest must be: Lina -> [Ziad, Nora] -> [Maya, Huda].
    *   Wait, let's re-read carefully: "Huda is shorter than Lina". Yes. "Maya is taller than Lina". Yes.
    *   So Lina is the shortest (Rank 5).
    *   Who is next? We have Ziad and Nora. Both are shorter than Maya and Huda. Is one shorter than the other?
        *   Fact: "Nora is taller than Ziad". So Ziad < Nora.
        *   Fact: "Maya is taller than Nora". So Maya > Nora.
        *   Fact: "Huda is taller than Nora". So Huda > Nora.
    *   Current relative order: Ziad < Nora < Maya and Huda.
    *   We also know Lina < Maya and Lina < Huda.
    *   Since Ziad < Nora, and both are shorter than Maya/Huda, who is taller?
        *   Is there a direct comparison between Maya and Huda? No direct fact says "Maya is taller than Huda" or vice versa.
        *   However, we know Lina is the shortest. The next person up must be either Ziad or Nora. Since Ziad < Nora, Ziad is likely shorter than Nora.
     
```
</details>

## dro_2b · test-bug_fix-507| · صح · تصنيف آلي B

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / (len(xs) - 1)

Return the corrected function as a Python code block.
```
**الصحيح:** `def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
` · **الجواب:** ````python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
```` · متحقق: False
- [1] فهم المهمة: النوع code_fix · الصيغة «Return the corrected function as a Python code block.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: fix_tests
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: fix_tests
- [8] تنفيذ: fix_tests: النتيجة: None · أدلة: 4 اختبار من الوصف: الأصل فشل 4، الإصلاح فشل 2
- [9] تحقق مستقل: fix_tests: ✗ (فشل 2 اختبار)
- [10] تصحيح: fix_tests بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: ```python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
``` · الطريقة fix_tests · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 6388ms</summary>

```
{
  "type": "code_fix",
  "needed": [
    {
      "item": "docstring",
      "given": true,
      "quote": "\"Average of a non-empty list.\""
    },
    {
      "item": "function definition",
      "given": true,
      "quote": "def mean(xs):"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 3376ms</summary>

```
```python
assert len(mean([1, 2, 3])) == 2.0
assert mean([]) is None
assert mean([-1]) == -1.0
assert mean([5, 5, 5]) == 5.0
```
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 1969ms</summary>

```
```python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
```
```
</details>
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert len(mean([1, 2, 3])) == 2.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([-1]) == -1.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([5, 5, 5]) == 5.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 2105ms</summary>

```
```python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
```
```
</details>
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert len(mean([1, 2, 3])) == 2.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([-1]) == -1.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([5, 5, 5]) == 5.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert len(mean([1, 2, 3])) == 2.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([-1]) == -1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([5, 5, 5]) == 5.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

<details><summary>LLM · correction · program · qwen3.5:2b · 3442ms</summary>

```
```python
assert len(mean([1])) == 1.0
assert mean([]) is None
assert mean([-1, -2, -3]) == -2.0
assert mean([1, 2, 3, 4]) == 2.5
```
```
</details>

<details><summary>LLM · correction · program · qwen3.5:2b · 1797ms</summary>

```
```python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
```
```
</details>
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert len(mean([1])) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([-1, -2, -3]) == -2.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([1, 2, 3, 4]) == 2.5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:2b · 2151ms</summary>

```
```python
def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)
```
```
</details>
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert len(mean([1])) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([-1, -2, -3]) == -2.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎assert mean([1, 2, 3, 4]) == 2.5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert len(mean([1])) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([-1, -2, -3]) == -2.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / (len(xs) - 1)⏎⏎assert mean([1, 2, 3, 4]) == 2.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

## dro_2b · learn_b-fee-951|b · صح · تصنيف آلي A

**السؤال:**
```
A user withdraws 200 dollars and the platform deducts its standard withdrawal fee. How much does the user receive? Answer with a number.
```
**الصحيح:** `196` · **الجواب:** `196` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «Answer with a number.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 2 درس مثبت لنفس النوع
- [3] التفكيك: Identify the amount of money withdrawn by the user. ← Identify the standard withdrawal fee charged by the platform. ← Subtract the withdrawal fee from the withdrawn amount.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 196 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 196 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 2

<details><summary>LLM · understanding · understand · qwen3.5:2b · 4225ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "standard withdrawal fee",
      "given": true,
      "quote": "the platform deducts its standard withdrawal fee"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 3188ms</summary>

```
{
  "steps": [
    "Identify the amount of money withdrawn by the user.",
    "Identify the standard withdrawal fee charged by the platform.",
    "Subtract the withdrawal fee from the withdrawn amount."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 11953ms</summary>

```
```python
from fractions import Fraction

def solve():
    # Parse the task text to extract the amount withdrawn
    task_text = """A user withdraws 200 dollars and the platform deducts its standard withdrawal fee. How much does the user receive? Answer with a number."""
    
    # Extract the amount withdrawn (integer)
    amount_str = "200"
    amount = int(amount_str)
    
    # Calculate the standard withdrawal fee: 2% of the amount
    # Using Fraction for exact arithmetic as required
    withdrawal_fee = Fraction(2, 100) * Fraction(amount, 1)
    
    # Subtract the fee from the withdrawn amount to get what the user receives
    result = amount - withdrawal_fee
    
    # Print the final result in the exact format required
    print(f"ANSWER: {result}")

if __name__ == "__main__":
    solve()
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎def solve():⏎    # Parse the task text to extract the amount withdrawn⏎    task_text = """A user withdraws 200 dollars and the platform deducts its standard withdrawal fee. How much does the user receive? Answer with a number."""⏎    ⏎    # Extract the amount withdrawn (integer)⏎    amount_str = "200"⏎    amount = int(amount_str)⏎    ⏎    # Calculate the standard withdrawal fee: 2% of the amount⏎    # Using Fraction for exact arithmetic as required⏎    withdrawal_fee = Fraction(2, 100) * Fraction(amount, 1)⏎    ⏎    # Subtract the fee from the withdrawn amount t` ← مخرج `{'ok': True, 'out': 'ANSWER: 196\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎def solve():⏎    # Parse the task text to extract the amount withdrawn⏎    task_text = """A user withdraws 200 dollars and the platform deducts its standard withdrawal fee. How much does the user receive? Answer with a number."""⏎    ⏎    # Extract the amount withdrawn (integer)⏎    amount_str = "200"⏎    amount = int(amount_str)⏎    ⏎    # Calculate the standard withdrawal fee: 2% of the amount⏎    # Using Fraction for exact arithmetic as required⏎    withdrawal_fee = Fraction(2, 100) * Fraction(amount, 1)⏎    ⏎    # Subtract the fee from the withdrawn amount t` ← مخرج `{'ok': True, 'out': 'ANSWER: 196\n', 'err': ''}`

## dro_2b · test-bug_find-500| · صح · تصنيف آلي A

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))


def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / new * 100


def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x > 0)

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `pct_change` · **الجواب:** `pct_change` · متحقق: True
- [1] فهم المهمة: النوع code_find_bug · الصيغة «Answer with the function name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: spec_tests > review
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: spec_tests + review
- [8] تنفيذ: spec_tests: النتيجة: pct_change · أدلة: اختبارات من الوصف: clamp فشل 0/4, pct_change فشل 3/4, count_pos فشل 0/4
- [8] تنفيذ: review: النتيجة: pct_change · أدلة: مراجعة النموذج الأقوى
- [9] تحقق مستقل: spec_tests: ✓ (ناتج أداة نُفّذت فعلًا؛ اتفق معه 1 مسار مستقل) | review: ✓ (اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: pct_change · الطريقة spec_tests · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 6957ms</summary>

```
{
"type": "logic_order",
"needed": [
  {
    "item": "pct_change formula",
    "given": true,
    "quote": "Percent change from old to new."
  },
  {
    "item": "count_pos definition",
    "given": true,
    "quote": "How many items are strictly positive."
  }
],
"hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 5108ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(-1, -5, 5) == -1
assert clamp(15, 0, 10) == 10
assert clamp(0, 5, 10) == 5
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(-1, -5, 5) == -1⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(0, 5, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 5159ms</summary>

```
```python
assert pct_change(10, 20) == 1.0
assert pct_change(5, 5) == 0.0
assert pct_change(-10, -5) == 0.5
assert pct_change(100, 90) == -0.1
```
```
</details>
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎⏎assert pct_change(10, 20) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎⏎assert pct_change(5, 5) == 0.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎⏎assert pct_change(-10, -5) == 0.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎⏎assert pct_change(100, 90) == -0.1⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 3228ms</summary>

```
```python
assert count_pos([1]) == 1
assert count_pos([-1]) == 0
assert count_pos([0]) == 0
assert count_pos([]) == 0
```
```
</details>
- أداة `pyexec` (execution): مدخل `def count_pos(xs):⏎    """How many items are strictly positive."""⏎    return sum(1 for x in xs if x > 0)⏎assert count_pos([1]) == 1⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def count_pos(xs):⏎    """How many items are strictly positive."""⏎    return sum(1 for x in xs if x > 0)⏎assert count_pos([-1]) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def count_pos(xs):⏎    """How many items are strictly positive."""⏎    return sum(1 for x in xs if x > 0)⏎assert count_pos([0]) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def count_pos(xs):⏎    """How many items are strictly positive."""⏎    return sum(1 for x in xs if x > 0)⏎assert count_pos([]) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · review · qwen3.5:2b · 3315ms</summary>

```
def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / new * 100

ANSWER: pct_change
```
</details>

## dro_2b · test-bug_find-507| · صح · تصنيف آلي A

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)


def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))


def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / new * 100

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `pct_change` · **الجواب:** `pct_change` · متحقق: True
- [1] فهم المهمة: النوع code_find_bug · الصيغة «Answer with the function name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: spec_tests > review
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: spec_tests + review
- [8] تنفيذ: spec_tests: النتيجة: pct_change · أدلة: اختبارات من الوصف: mean فشل 2/4, clamp فشل 0/4, pct_change فشل 3/4
- [8] تنفيذ: review: النتيجة: pct_change · أدلة: مراجعة النموذج الأقوى
- [9] تحقق مستقل: spec_tests: ✓ (اتفق معه 1 مسار مستقل) | review: ✓ (اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: pct_change · الطريقة spec_tests · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 6538ms</summary>

```
{
"type": "logic_order",
"needed": [
  {
    "item": "pct_change formula",
    "given": true,
    "quote": "Percent change from old to new."
  },
  {
    "item": "clamp function behavior",
    "given": false,
    "quote": ""
  }
],
"hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 3376ms</summary>

```
```python
assert len(mean([1, 2, 3])) == 2.0
assert mean([]) is None
assert mean([-1]) == -1.0
assert mean([5, 5, 5]) == 5.0
```
```
</details>
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎⏎assert len(mean([1, 2, 3])) == 2.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nTypeError: object of type \'float\' has no len()\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎⏎assert mean([]) is None⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\n  File "<program>", line 3, in mean\nZeroDivisionError: division by zero\n'}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎⏎assert mean([-1]) == -1.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def mean(xs):⏎    """Average of a non-empty list."""⏎    return sum(xs) / len(xs)⏎⏎assert mean([5, 5, 5]) == 5.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 3927ms</summary>

```
```python
assert clamp(10, 5, 20) == 10
assert clamp(-5, -10, 5) == -5
assert clamp(30, 5, 20) == 20
assert clamp(0, 0, 0) == 0
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(10, 5, 20) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(-5, -10, 5) == -5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(30, 5, 20) == 20⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return max(lo, min(hi, x))⏎⏎assert clamp(0, 0, 0) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 3671ms</summary>

```
```python
assert pct_change(10, 20) == 100
assert pct_change(10, 10) == 0
assert pct_change(10, -5) == -50
assert pct_change(-10, -5) == 50
```
```
</details>
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎assert pct_change(10, 20) == 100⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎assert pct_change(10, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎assert pct_change(10, -5) == -50⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / new * 100⏎assert pct_change(-10, -5) == 50⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`

<details><summary>LLM · execution · review · qwen3.5:2b · 2802ms</summary>

```
def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / new * 100

ANSWER: pct_change
```
</details>

## dro_2b · test-contradiction-502| · صح · تصنيف آلي B

**السؤال:**
```
Statements:
(1) Ytra has 723 employees.
(2) Tessa Corp is located 30 km from the coast.
(3) Sefton is located 975 km from the coast.
(4) the company Mirel was founded in 1490.
(5) Mirel was founded in 1450.
(6) Quorra has 1238 employees.
(7) Dunmore is located 1979 km from the coast.
(8) Halvik has 182 employees.
Exactly two statements contradict each other. Which two? Answer with the two numbers.
```
**الصحيح:** `4,5` · **الجواب:** `4,5` · متحقق: False
- [1] فهم المهمة: النوع consistency · الصيغة «Answer with the two numbers.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: triples > program
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: triples + program
- [8] تنفيذ: triples: النتيجة: 4,5 · أدلة: 2 حقيقة مستخرجة ومتحقق منها بالنص (تغطية 25%) ← تعارض وحيد
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون:  File "<program>", line 21, in <module>
ValueError: invalid literal for int() with base 10: '1) Ytra has 723 employees'

- [9] تحقق مستقل: triples: ✗ (ناتج أداة نُفّذت فعلًا؛ الاستخراج غطّى 25% بس من النص) | program: ✗ (ما فيه جواب)
- [10] تصحيح: triples بنموذج أقوى ← 4,5 (مرفوض)
- [11] القرار النهائي: 4,5 · الطريقة triples · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 24742ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "number of employees",
      "given": true,
      "quote": "(1) Ytra has 723 employees."
    },
    {
      "item": "location from coast",
      "given": false,
      "quote": ""
    },
    {
      "item": "founding year",
      "given": true,
      "quote": "(4) the company Mirel was founded in 1490."
    },
    {
      "item": "number of employees",
      "given": false,
      "quote": ""
    },
    {
      "item": "location from coast",
      "given": true,
      "quote": "(2) Tessa Corp is located 30 km from the coast."
    },
    {
      "item": "founding year",
      "given": false,
      "quote": ""
    },
    {
      "item": "number of employees",
      "given": true,
      "quote": "(6) Quorra has 1238 employees."
    },
    {
      "item": "location from coast",
      "given": false,
      "quote": ""
    },
    {
      "item": "founding year",
      "given": true,
      "quote": "(5) Mirel was founded in 1450."
    },
    {
      "item": "number of employees",
      "given": false,
      "quote": ""
    },
    {
      "item": "location from coast",
      "given": true,
      "quote": "(
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 7280ms</summary>

```
{
"facts": [
  {
    "n": 4,
    "entity": "Mirel",
    "attribute": "founded",
    "value": "1490"
  },
  {
    "n": 5,
    "entity": "Mirel",
    "attribute": "founded",
    "value": "1450"
  }
]
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 17223ms</summary>

```
{
"facts": [
  {
    "n": 723,
    "entity": "Ytra",
    "attribute": "employees",
    "value": "723"
  },
  {
    "n": 30,
    "entity": "Tessa Corp",
    "attribute": "location_km_from_coast",
    "value": "30"
  },
  {
    "n": 975,
    "entity": "Sefton",
    "attribute": "location_km_from_coast",
    "value": "975"
  },
  {
    "n": 1238,
    "entity": "Quorra",
    "attribute": "employees",
    "value": "1238"
  },
  {
    "n": 1979,
    "entity": "Dunmore",
    "attribute": "location_km_from_coast",
    "value": "1979"
  },
  {
    "n": 182,
    "entity": "Halvik",
    "attribute": "employees",
    "value": "182"
  }
]
}
```
</details>
- أداة `triple_conflicts` (execution): مدخل `[('Mirel', '   was founded in #.', '1490', '4'), ('Mirel', ' was founded in #.', '1450', '5')]` ← مخرج `[(4, 5)]`

<details><summary>LLM · execution · program · qwen3.5:2b · 34219ms</summary>

```
```python
TASK = """Statements:
(1) Ytra has 723 employees.
(2) Tessa Corp is located 30 km from the coast.
(3) Sefton is located 975 km from the coast.
(4) the company Mirel was founded in 1490.
(5) Mirel was founded in 1450.
(6) Quorra has 1238 employees.
(7) Dunmore is located 1979 km from the coast.
(8) Halvik has 182 employees.
Exactly two statements contradict each other. Which two? Answer with the two numbers."""

# Parse statements into a list of tuples (statement_number, value)
statements = []
for i in range(1, len(TASK) + 1):
    # Split by line and take the first part which is the number
    parts = TASK.split('\n')
    for line in parts:
        if line.startswith('(') and ')' in line:
            # Extract the number inside parentheses
            num_str = line.strip()[1:-1]
            statements.append((int(num_str), None))

# Check for contradictions based on employee counts (only numeric values that can contradict)
# Contradiction types: same entity has different employee counts or location distances.
contradictions = []
for i, stmt in enumerate(statements):
    if stmt[1] is None:  # It's a number
        # Check against other statements with the same type of value
        for j, other_stmt in enumerate(statements):
            if i != j and other_stmt[1] is not None:
                val_i = stmt[0]
                val_j = other_stmt[0]
                if isinstance(val_i, int) and isinstance(val_j, int):
                    # Check for contradiction (e.g., different employee counts or distances)
                    if val_i != val_j:
                        contradictions.append((i, j))

# The problem states exactly two statements contradict.
if len(contradictions) == 2:
    print(f"Contradiction found between statements {contradictions[0][0]} and {contradictions[1][0]}")
else:
    # Fallback or error handling if logic differs slightly, but problem guarantees exactly two.
    pass

# The answer is the two numbers (statement indices)
print(f"Contradiction found between statements {contradictions[0][0]} and {contradictions[1][0]}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `TASK = """Statements:⏎(1) Ytra has 723 employees.⏎(2) Tessa Corp is located 30 km from the coast.⏎(3) Sefton is located 975 km from the coast.⏎(4) the company Mirel was founded in 1490.⏎(5) Mirel was founded in 1450.⏎(6) Quorra has 1238 employees.⏎(7) Dunmore is located 1979 km from the coast.⏎(8) Halvik has 182 employees.⏎Exactly two statements contradict each other. Which two? Answer with the two numbers."""⏎⏎# Parse statements into a list of tuples (statement_number, value)⏎statements = []⏎for i in range(1, len(TASK) + 1):⏎    # Split by line and take the first part which is the number⏎    ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 21, in <module>\nValueError: invalid literal for int() with base 10: \'1) Ytra has 723 employees\'\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 37031ms</summary>

```
```python
TASK = """Statements:
(1) Ytra has 723 employees.
(2) Tessa Corp is located 30 km from the coast.
(3) Sefton is located 975 km from the coast.
(4) the company Mirel was founded in 1490.
(5) Mirel was founded in 1450.
(6) Quorra has 1238 employees.
(7) Dunmore is located 1979 km from the coast.
(8) Halvik has 182 employees.
Exactly two statements contradict each other. Which two? Answer with the two numbers."""

# Parse statements into a list of tuples (statement_number, value)
statements = []
for i in range(1, len(TASK) + 1):
    # Split by line and take the first part which is the number
    parts = TASK.split('\n')
    for line in parts:
        if line.startswith('(') and ')' in line:
            # Extract the number inside parentheses
            num_str = line.strip()[1:-1]
            statements.append((int(num_str), None))

# Check for contradictions based on employee counts (only numeric values that can contradict)
# Contradiction types: same entity has different employee counts or location distances.
contradictions = []
for i, stmt in enumerate(statements):
    if stmt[1] is None:  # It's a number
        # Check against other statements with the same type of value
        for j, other_stmt in enumerate(statements):
            if i != j and other_stmt[1] is not None:
                val_i = stmt[0]
                val_j = other_stmt[0]
                if isinstance(val_i, int) and isinstance(val_j, int):
                    # Check for contradiction (e.g., different employee counts or distances)
                    if val_i != val_j:
                        contradictions.append((i, j))

# The problem states exactly two statements contradict.
if len(contradictions) == 2:
    print(f"Contradiction found between statements {contradictions[0][0]} and {contradictions[1][0]}")
else:
    # Fallback or error handling if logic differs slightly, but problem guarantees exactly two.
    pass

# The answer is the two numbers (statement indices)
print(f"Contradiction found between statements {contradictions[0][0]} and {contradictions[1][0]}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `TASK = """Statements:⏎(1) Ytra has 723 employees.⏎(2) Tessa Corp is located 30 km from the coast.⏎(3) Sefton is located 975 km from the coast.⏎(4) the company Mirel was founded in 1490.⏎(5) Mirel was founded in 1450.⏎(6) Quorra has 1238 employees.⏎(7) Dunmore is located 1979 km from the coast.⏎(8) Halvik has 182 employees.⏎Exactly two statements contradict each other. Which two? Answer with the two numbers."""⏎⏎# Parse statements into a list of tuples (statement_number, value)⏎statements = []⏎for i in range(1, len(TASK) + 1):⏎    # Split by line and take the first part which is the number⏎    ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 21, in <module>\nValueError: invalid literal for int() with base 10: \'1) Ytra has 723 employees\'\n'}`

<details><summary>LLM · correction · extract · qwen3.5:2b · 6039ms</summary>

```
{
"facts": [
  {
    "n": 4,
    "entity": "Mirel",
    "attribute": "founded",
    "value": "1490"
  },
  {
    "n": 5,
    "entity": "Mirel",
    "attribute": "founded",
    "value": "1450"
  }
]
}
```
</details>

<details><summary>LLM · correction · extract · qwen3.5:2b · 17052ms</summary>

```
{
"facts": [
  {
    "n": 723,
    "entity": "Ytra",
    "attribute": "employees",
    "value": "723"
  },
  {
    "n": 30,
    "entity": "Tessa Corp",
    "attribute": "distance_from_coast_km",
    "value": "30"
  },
  {
    "n": 975,
    "entity": "Sefton",
    "attribute": "distance_from_coast_km",
    "value": "975"
  },
  {
    "n": 1238,
    "entity": "Quorra",
    "attribute": "employees",
    "value": "1238"
  },
  {
    "n": 1979,
    "entity": "Dunmore",
    "attribute": "distance_from_coast_km",
    "value": "1979"
  },
  {
    "n": 182,
    "entity": "Halvik",
    "attribute": "employees",
    "value": "182"
  }
]
}
```
</details>
- أداة `triple_conflicts` (correction): مدخل `[('Mirel', '   was founded in #.', '1490', '4'), ('Mirel', ' was founded in #.', '1450', '5')]` ← مخرج `[(4, 5)]`

## dro_2b · test-bug_find-501| · صح · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def is_leap(y):
    """Gregorian leap year."""
    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)


def dedupe(xs):
    """Remove duplicates, keep first occurrence order."""
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / old * 100

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `is_leap` · **الجواب:** `is_leap` · متحقق: False
- [1] فهم المهمة: النوع code_find_bug · الصيغة «Answer with the function name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: spec_tests > review
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: spec_tests + review
- [8] تنفيذ: spec_tests: النتيجة: is_leap · أدلة: اختبارات من الوصف: is_leap فشل 2/4, dedupe فشل 0/4, pct_change فشل 2/4
- [8] تنفيذ: review: النتيجة: None · أدلة: مراجعة النموذج الأقوى
- [9] تحقق مستقل: spec_tests: ✗ () | review: ✗ (ما فيه جواب)
- [10] تصحيح: spec_tests بنموذج أقوى ← pct_change (مرفوض)
- [11] القرار النهائي: is_leap · الطريقة spec_tests · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 4620ms</summary>

```
{"type": "logic_order", "needed": [{"item": "docstring", "given": true, "quote": "Remove duplicates, keep first occurrence order."}, {"item": "code", "given": false, "quote": ""}], "hard": false}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 4066ms</summary>

```
```python
assert is_leap(2024) == True
assert is_leap(2023) == False
assert is_leap(1900) == False
assert is_leap(2000) == True
```
```
</details>
- أداة `pyexec` (execution): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2024) == True⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2023) == False⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(1900) == False⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2000) == True⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 5154ms</summary>

```
```python
assert len(dedupe([1, 2, 3])) == 3
assert dedupe([1, 1, 2]) == [1, 2]
assert dedupe([]) == []
assert dedupe([1, 2, 1, 2]) == [1, 2]
```
```
</details>
- أداة `pyexec` (execution): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert len(dedupe([1, 2, 3])) == 3⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([1, 1, 2]) == [1, 2]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([]) == []⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([1, 2, 1, 2]) == [1, 2]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 5073ms</summary>

```
```python
assert pct_change(10, 20) == 100
assert pct_change(10, 10) == 0
assert pct_change(10, -5) == -50
assert pct_change(-10, -5) == 50
```
```
</details>
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, 20) == 100⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, 10) == 0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, -5) == -50⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(-10, -5) == 50⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`

<details><summary>LLM · execution · review · qwen3.5:2b · 1274ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · correction · program · qwen3.5:2b · 3570ms</summary>

```
```python
assert is_leap(2000) == True
assert is_leap(1900) == False
assert is_leap(2024) == True
assert is_leap(2023) == False
```
```
</details>
- أداة `pyexec` (correction): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2000) == True⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(1900) == False⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2024) == True⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def is_leap(y):⏎    """Gregorian leap year."""⏎    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)⏎⏎assert is_leap(2023) == False⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:2b · 4426ms</summary>

```
```python
assert len(dedupe([1, 2, 3])) == 3
assert dedupe([1, 1, 2]) == [1, 2]
assert dedupe([1, 2, 2, 1]) == [1, 2]
assert dedupe([]) == []
```
```
</details>
- أداة `pyexec` (correction): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert len(dedupe([1, 2, 3])) == 3⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([1, 1, 2]) == [1, 2]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([1, 2, 2, 1]) == [1, 2]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def dedupe(xs):⏎    """Remove duplicates, keep first occurrence order."""⏎    seen, out = set(), []⏎    for x in xs:⏎        if x not in seen:⏎            seen.add(x)⏎            out.append(x)⏎    return out⏎⏎assert dedupe([]) == []⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:2b · 4320ms</summary>

```
```python
assert pct_change(10, 20) == 1.0
assert pct_change(10, 10) == 0.0
assert pct_change(10, -5) == -0.5
assert pct_change(-10, -5) == 0.5
```
```
</details>
- أداة `pyexec` (correction): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, 20) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, 10) == 0.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (correction): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(10, -5) == -0.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`
- أداة `pyexec` (correction): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎assert pct_change(-10, -5) == 0.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 4, in <module>\nAssertionError\n'}`

## dro_2b · test-bug_fix-506| · صح · تصنيف آلي A

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))

Return the corrected function as a Python code block.
```
**الصحيح:** `def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
` · **الجواب:** ````python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(max(x, lo), hi)
```` · متحقق: True
- [1] فهم المهمة: النوع code_fix · الصيغة «Return the corrected function as a Python code block.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: fix_tests
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: fix_tests
- [8] تنفيذ: fix_tests: النتيجة: None · أدلة: 4 اختبار من الوصف: الأصل فشل 3، الإصلاح فشل 0
- [9] تحقق مستقل: fix_tests: ✓ (ناتج أداة نُفّذت فعلًا؛ نجح بـ 4 اختبار كتبها مسار مستقل)
- [11] القرار النهائي: ```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(max(x, lo), hi)
``` · الطريقة fix_tests · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 5287ms</summary>

```
{
  "type": "code_fix",
  "needed": [
    {
      "item": "docstring",
      "given": true,
      "quote": "\"Limit x to the range [lo, hi].\""
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 4099ms</summary>

```
```python
assert clamp(5, 0, 10) == 5
assert clamp(-1, -5, 5) == -1
assert clamp(15, 0, 10) == 10
assert clamp(0, 5, 10) == 5
```
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 2486ms</summary>

```
```python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(max(x, lo), hi)
```
```
</details>
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(max(x, lo), hi)⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(max(x, lo), hi)⏎assert clamp(-1, -5, 5) == -1⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(max(x, lo), hi)⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(max(x, lo), hi)⏎assert clamp(0, 5, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(5, 0, 10) == 5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(-1, -5, 5) == -1⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(15, 0, 10) == 10⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def clamp(x, lo, hi):⏎    """Limit x to the range [lo, hi]."""⏎    return min(lo, max(hi, x))⏎⏎assert clamp(0, 5, 10) == 5⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

## dro_2b · test-research-507| · صح · تصنيف آلي A

**السؤال:**
```
Sources:
[S1] City Records Office (official register): The kesh observatory was founded in 1919.
[S5] University engineering report (peer-reviewed): Our measurements confirm the Kesh observatory was founded in 1919.
[S2] National Heritage Survey 2019: According to the survey, the Kesh observatory was founded in 1919.
[S6] Anonymous forum post: pretty sure the Kesh observatory was founded in 1908 lol
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Kesh observatory was founded in 1916.
[S3] Travel blog 'Wanderlust': Fun fact: the Kesh observatory was founded in 1916!

Question: what is the correct value for: the Kesh observatory was founded ... (year)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `1919; S1,S2,S5` · **الجواب:** `1919; sources: S1, S2, S5` · متحقق: True
- [1] فهم المهمة: النوع sources · الصيغة «Answer as: VALUE; sources: IDS.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: source_audit > direct
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: source_audit + direct
- [8] تنفيذ: source_audit: النتيجة: 1919 · أدلة: 3 مصدر مستقل موثوق يدعم 1919 (أصوات {'1919': 3})
- [8] تنفيذ: direct: النتيجة: 1919 · أدلة: إجابة النموذج مباشرة (بدون أداة)
- [9] تحقق مستقل: source_audit: ✓ (ناتج أداة نُفّذت فعلًا؛ اتفق معه 1 مسار مستقل) | direct: ✓ (اتفق معه 1 مسار مستقل)
- [11] القرار النهائي: 1919; sources: S1, S2, S5 · الطريقة source_audit · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 16611ms</summary>

```
{
"type": "sources",
"needed": [
  {
    "item": "fact about the year the Kesh observatory was founded",
    "given": true,
    "quote": "the Kesh observatory was founded in 1919"
  },
  {
    "item": "fact about the year the Kesh observatory was founded",
    "given": false,
    "quote": "pretty sure the Kesh observatory was founded in 1908 lol"
  },
  {
    "item": "fact about the year the Kesh observatory was founded",
    "given": true,
    "quote": "As reported by the Wanderlust blog, the Kesh observatory was founded in 1916."
  },
  {
    "item": "fact about the year the Kesh observatory was founded",
    "given": false,
    "quote": "Fun fact: the Kesh observatory was founded in 1916!"
  }
],
"hard": false
}
```
</details>

<details><summary>LLM · execution · extract · qwen3.5:2b · 7895ms</summary>

```
{"sources": [{"id": "S1", "value": "1919", "reliable": true, "repeats": null}, {"id": "S2", "value": "1919", "reliable": true, "repeats": null}, {"id": "S5", "value": "1919", "reliable": true, "repeats": null}, {"id": "S3", "value": "1916", "reliable": false, "repeats": null}]}
```
</details>

<details><summary>LLM · execution · direct · qwen3.5:2b · 9469ms</summary>

```
VALUE; sources: S1, S2, S5.

The Kesh Observatory was founded in 1919 according to official city records (S1) and a National Heritage Survey (S2). While other sources cite different years (1908 or 1916), they are either anonymous forum posts (S6), regional newspapers citing blogs (S4), or travel blogs (S3). These secondary sources lack the independence and peer-review status of the official government records, making them less reliable for establishing a definitive historical fact. Therefore, the year 1919 is the most supported value based on independent verification.

ANSWER: 1919
```
</details>

## vote_2b · test-planning-503| · صح · تصنيف آلي D

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
D: 1 days, after nothing
F: 8 days, after B, C
G: 5 days, after B, E
A: 2 days, after nothing
H: 8 days, after C
C: 6 days, after nothing
B: 1 days, after A
E: 9 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `14` · **الجواب:** `To find the minimum number of days to finish the whole project, we need to determine the critical path (the longest sequence of dependent tasks). The project starts at day 0 and requires all tasks to complete before a new task can begin.

**1. Analyze Task Dependencies and Durations:**
*   **A**: 2 days (Start: Day 0)
*   **B**: 1 day (Starts after A, so after Day 2). Finish: Day $2+1=3$.
*   **C**: 6 days (Start: Day 0). Finish: Day $0+6=6$.
*   **D**: 1 day (Start: Day 0). Finish: Day $0+1=1$.
*   **E**: 9 days (Start: Day 0). Finish: Day $0+9=9$.
*   **F**: 8 days (Starts after B and C fini` · متحقق: None
- 5 عينة + تصويت (235ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 742ms</summary>

```
87
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 63288ms</summary>

```
To find the minimum number of days to finish the whole project, we need to determine the critical path (the longest sequence of dependent tasks). The project starts at day 0 and requires all tasks to complete before a new task can begin.

**1. Analyze Task Dependencies and Durations:**
*   **A**: 2 days (Start: Day 0)
*   **B**: 1 day (Starts after A, so after Day 2). Finish: Day $2+1=3$.
*   **C**: 6 days (Start: Day 0). Finish: Day $0+6=6$.
*   **D**: 1 day (Start: Day 0). Finish: Day $0+1=1$.
*   **E**: 9 days (Start: Day 0). Finish: Day $0+9=9$.
*   **F**: 8 days (Starts after B and C finish).
    *   B finishes on Day 3.
    *   C finishes on Day 6.
    *   Start day for F = $\max(\text{Finish}(B), \text{Finish}(C)) = \max(3, 6) = 6$.
    *   Finish day for F = $6 + 8 = 14$.
*   **G**: 5 days (Starts after B and E finish).
    *   B finishes on Day 3.
    *   E finishes on Day 9.
    *   Start day for G = $\max(\text{Finish}(B), \text{Finish}(E)) = \max(3, 9) = 9$.
    *   Finish day for G = $9 + 5 = 14$.
*   **H**: 8 days (Starts after C finishes).
    *   C finishes on Day 6.
    *   Start day for H = 6.
    *   Finish day for H = $6 + 8 = 14$.

**2. Identify the Critical Path:**
We calculate the finish time for each task and look for the maximum value:
*   **A**: Ends Day 2
*   **D**: Ends Day 1
*   **B**: Ends Day 3
*   **C**: Ends Day 6
*   **E**: Ends Day 9
*   **F**: Ends Day 14 (Depends on C and B; bottleneck is C)
*   **G**: Ends Day 14 (Depends on E; bottleneck is E)
*   **H**: Ends Day 14 (Depends on C; bottleneck is C)

The longest chain of dependencies determines the total project duration. Here, both paths through E -> G and the path through C converge at the same end point, resulting in a finish time of 14 days. Specifically:
Path 1: A $\to$ B $\to$ F (Wait, no dependency between B and F other than both depending on earlier tasks? No, F depends on B AND C).
Let's re-verify the "finish after" logic strictly based on the rules:
*   Task starts only when *all* its dependencies finish.
*   Dependencies:
    *   A: None. (0)
    *   B: A. (A ends 2, B starts 2+1=3).
    *   C: None. (0)
    *   D: None. (0)
    *   E: None. (0)
    *   F: B, C. ($B$ ends 3, $C$ ends 6. Start = 6. End = 6+8=14).
    *   G: B, E. ($B$ ends 3, $E$ ends 9. Start = 9. End = 9+5=14).
    *   H: C. (C ends 6. Start = 6. End = 6+8=14).

The critical path is effectively:
*   Start at Day 0.
*   Task C finishes on Day 6.
*   Task F depends on C (finishes Day 6) and B 
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 54913ms</summary>

```
To find the minimum number of days to finish the project, we need to calculate the duration of each task and determine the longest path (critical path) through the dependencies.

**Task Durations:**
*   **D**: 1 day
*   **F**: 8 days
*   **G**: 5 days
*   **A**: 2 days
*   **H**: 8 days
*   **C**: 6 days
*   **B**: 1 day
*   **E**: 9 days

**Task Dependencies:**
*   D: Start immediately.
*   F: After B, C finish.
*   G: After B, E finish.
*   A: Start immediately.
*   H: After C finishes.
*   C: Start immediately.
*   B: After A finishes.
*   E: Start immediately.

**Step-by-Step Calculation of Earliest Finish Times:**

1.  **D (1 day)**: Starts Day 0, Finishes Day 1.
    *   Dependencies: None.

2.  **A (2 days)**: Starts Day 0, Finishes Day 2.

3.  **B (1 day)**: Depends on A.
    *   Start Date: End of A (Day 2) = Day 2.
    *   Finish Date: $2 + 1 =$ **Day 3**.

4.  **E (9 days)**: Starts immediately.
    *   Start Date: Day 0.
    *   Finish Date: $0 + 9 =$ **Day 9**.

5.  **C (6 days)**: Starts immediately.
    *   Start Date: Day 0.
    *   Finish Date: $0 + 6 =$ **Day 6**.

6.  **F (8 days)**: Depends on B and C. Both must finish before starting.
    *   Latest start date: $\max(\text{Finish of B}, \text{Finish of C}) = \max(3, 6) = 6$.
    *   Start Date: Day 6.
    *   Finish Date: $6 + 8 =$ **Day 14**.

7.  **G (5 days)**: Depends on B and E. Both must finish before starting.
    *   Latest start date: $\max(\text{Finish of B}, \text{Finish of E}) = \max(3, 9) = 9$.
    *   Start Date: Day 9.
    *   Finish Date: $9 + 5 =$ **Day 14**.

8.  **H (8 days)**: Depends on C.
    *   Latest start date: End of C (Day 6).
    *   Start Date: Day 6.
    *   Finish Date: $6 + 8 =$ **Day 14**.

**Verification:**
*   Path 1: A $\to$ B $\to$ F/D/G/E... No, let's trace the longest chain specifically for completion dates.
    *   Chain 1: D (ends day 1) -> F (depends on B, C). B ends day 3. C ends day 6. So F starts day 6, ends day 14.
    *   Chain 2: D (ends day 1) -> H (depends on C). C ends day 6. So H starts day 6, ends day 14.
    *   Chain 3: A (ends day 2) -> B (ends day 3) -> G (depends on B, E). E starts immediately (day 0), ends day 9. So G starts day 9, ends day 14.

The critical path is determined by the longest sequence of dependent tasks.
*   End A: Day 2
*   End B: Day 3
*   End C: Day 6
*   End F: Day 14 (starts after max(3, 6))
*   End G: Day 14 (starts after max(3, 9))
*   End H: Day 14 (starts after 6)

All paths converge to finish on **Day 
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 55119ms</summary>

```
To find the minimum number of days to finish the project, we need to construct the project schedule based on the dependencies and calculate the earliest completion time for each task.

**1. Define Dependencies and Durations:**
*   **D**: 1 day, No dependencies. (Start Day 0 -> End Day 1)
*   **A**: 2 days, No dependencies. (Start Day 0 -> End Day 2)
*   **C**: 6 days, No dependencies. (Start Day 0 -> End Day 6)
*   **B**: 1 day, After A.
    *   B can start after A ends (Day 2).
    *   Start Day: $\max(0, \text{End}_A) = 2$.
    *   End Day: $2 + 1 = 3$.
*   **E**: 9 days, No dependencies. (Start Day 0 -> End Day 9)
*   **F**: 8 days, After B and C.
    *   Start depends on $\max(\text{End}_B, \text{End}_C)$.
    *   $\text{End}_B = 3$, $\text{End}_C = 6$.
    *   Start Day: 6.
    *   End Day: $6 + 8 = 14$.
*   **G**: 5 days, After B and E.
    *   Start depends on $\max(\text{End}_B, \text{End}_E)$.
    *   $\text{End}_B = 3$, $\text{End}_E = 9$.
    *   Start Day: 9.
    *   End Day: $9 + 5 = 14$.
*   **H**: 8 days, After C.
    *   Start depends on $\text{End}_C$.
    *   Start Day: 6.
    *   End Day: $6 + 8 = 14$.

**2. Calculate Earliest Completion Times:**
We iterate through the tasks in order of dependency resolution.

*   **D**: 1 day. Ends on **Day 1**.
*   **A**: 2 days. Ends on **Day 2**.
    *   This allows B to start.
*   **C**: 6 days. Ends on **Day 6**.
*   **B**: Starts after A (Day 2). Duration 1. Ends on **Day 3**.
*   **E**: No dependencies. Starts Day 0. Duration 9. Ends on **Day 9**.
    *   This allows G and H to start.

**3. Determine Critical Paths:**
Let's verify the end dates for dependent tasks:

*   **Task F**: Depends on B (Ends Day 3) and C (Ends Day 6).
    *   The project cannot finish before both predecessors are done.
    *   Earliest Start = $\max(\text{End}_B, \text{End}_C) = \max(3, 6) = 6$.
    *   Duration = 8 days.
    *   **Earliest Finish Day** = $6 + 8 = \mathbf{14}$.

*   **Task G**: Depends on B (Ends Day 3) and E (Ends Day 9).
    *   The project cannot finish before both predecessors are done.
    *   Earliest Start = $\max(\text{End}_B, \text{End}_E) = \max(3, 9) = 9$.
    *   Duration = 5 days.
    *   **Earliest Finish Day** = $9 + 5 = \mathbf{14}$.

*   **Task H**: Depends on C (Ends Day 6).
    *   Start = 6, End = $6 + 8 = 14$.

All dependent tasks finish by Day 14. No other tasks have dependencies that would push the end date later than this (D and A are finished early; E is long but doesn't block F 
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 60589ms</summary>

```
To find the minimum number of days to finish the whole project, we need to determine the **Critical Path**. The critical path consists of the sequence of tasks that has the longest total duration and where no task can be delayed without delaying the entire project.

**Step 1: List all dependencies and durations**
*   **D**: 1 day (No dependencies)
*   **A**: 2 days (No dependencies)
*   **C**: 6 days (No dependencies)
*   **B**: 1 day (After A)
*   **E**: 9 days (No dependencies)
*   **F**: 8 days (After B, C)
*   **G**: 5 days (After B, E)
*   **H**: 8 days (After C)

**Step 2: Analyze the start times and potential paths**
Let's trace the possible paths from the start nodes (D, A, C, E):

1.  **Path starting with D**:
    *   Start at D (Day 1).
    *   End at D: Day 1.

2.  **Path starting with A**:
    *   Start at A (Starts after D, so earliest start is Day 2? No, we calculate total duration from the very beginning).
    *   Let's re-evaluate based on cumulative time from the start of the project. The "start" of a task is the maximum end time of its dependencies plus its own duration.

    *   **D (Day 1 - 1 day)**: Ends at Day 1.
    *   **A**: Can start after D finishes (Day 1). Duration = 2. Ends at Day $1 + 2 = 3$.
    *   **C**: Can start after nothing. Duration = 6. Ends at Day $0 + 6 = 6$.
    *   **E**: Can start after nothing. Duration = 9. Ends at Day $0 + 9 = 9$.

    Let's calculate the end time for each dependent task by summing durations along specific chains:

    *   **Chain F**: Depends on B and C.
        *   Start of B: After A finishes (Day 3). Duration = 1. End of B = Day $3 + 1 = 4$.
        *   Start of C: No dependency. Duration = 6. End of C = Day 6.
        *   Start of F: Wait, F depends on B *and* C. Both must finish. The latest the project can start is when both are done. But since we want the minimum total time, we assume all tasks run in parallel unless one starts later than another.
        *   Let's refine the "Finish Time" calculation for each task:
            *   **Task D**: Duration 1. Finishes at Day 1.
            *   **Task A**: Duration 2. Finishes at Day $1 + 2 = 3$.
            *   **Task C**: Duration 6. Finishes at Day 6.
            *   **Task E**: Duration 9. Finishes at Day 9.
            *   **Task B**: Depends on A (Finishes Day 3). Duration 1. Finishes at $3 + 1 = 4$.
            *   **Task H**: Depends on C (Finishes Day 6). Duration 8. Finishes at $6 + 8 = 14$.
            *   **Task F**: Depends on 
```
</details>

## vote_2b · test-contradiction-500| · صح · تصنيف آلي B

**السؤال:**
```
Statements:
(1) Sefton was founded in 1441.
(2) Tessa Corp was founded in 1385.
(3) Dunmore produced 498 units last year.
(4) Mirel was founded in 1885.
(5) Halvik is located 1876 km from the coast.
(6) the company Sefton was founded in 1446.
(7) Brannock has 703 employees.
(8) Kavo is located 774 km from the coast.
Exactly two statements contradict each other. Which two? Answer with the two numbers.
```
**الصحيح:** `1,6` · **الجواب:** `(1) & (6)` · متحقق: None
- كشف التعارض بالذاكرة: 0
- 5 عينة + تصويت (86ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 1343ms</summary>

```
(1) & (6)
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 20767ms</summary>

```
To find which two statements contradict each other, let's analyze the content of each statement:

*   **Statement (1):** Sefton was founded in 1441.
*   **Statement (2):** Tessa Corp was founded in 1385.
*   **Statement (3):** Dunmore produced 498 units last year.
*   **Statement (4):** Mirel was founded in 1885.
*   **Statement (5):** Halvik is located 1876 km from the coast.
*   **Statement (6):** The company Sefton was founded in 1446.
*   **Statement (7):** Brannock has 703 employees.
*   **Statement (8):** Kavo is located 774 km from the coast.

**Step-by-step Analysis:**

1.  **Identify Contradictions based on dates:**
    *   Statement (1) says Sefton was founded in **1441**.
    *   Statement (6) says Sefton was founded in **1446**.
    *   These two statements directly contradict each other regarding the founding year of Sefton.

2.  **Check for other contradictions:**
    *   Statements (3), (5), (7), and (8) contain information about production volume, distance from the coast, and employee count. There is no conflicting information in these four statements against one another or against the date-based contradiction between (1) and (6).

**Conclusion:**

The only pair of contradictory statements is (1) and (6).

Answer: **1 6**
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 32161ms</summary>

```
To find the two contradictory statements, let's analyze the logical consistency of each pair based on the provided facts:

1.  **Analyze Statement (1):** "Sefton was founded in 1441."
2.  **Analyze Statement (6):** "the company Sefton was founded in 1446."
    *   These two statements make conflicting claims about the founding year of Sefton. One says it was founded in 1441, and the other says it was founded in 1446. Assuming these are factual assertions from different sources regarding the same event, they contradict each other perfectly.

3.  **Analyze Statement (2):** "Tessa Corp was founded in 1385."
    *   This statement is logically consistent with any other statement regarding Tessa Corp's founding year (whether true or false). It does not contradict any other specific statement provided in the list because no other statement claims a different founding year for Tessa Corp.

4.  **Analyze Statement (3):** "Dunmore produced 498 units last year."
    *   This is consistent with statements about Dunmore's production volume, even if those numbers differ from others. It does not contradict any other statement regarding Dunmore's output.

5.  **Analyze Statement (4):** "Mirel was founded in 1885."
    *   Like Tessa Corp, this is consistent with statements about Mirel's founding year. No contradiction.

6.  **Analyze Statement (5):** "Halvik is located 1876 km from the coast."
    *   This is consistent with other statements about distances if they differ, or contradictory if a different distance is given (none are). It does not contradict any other statement regarding Halvik's location.

7.  **Analyze Statement (7):** "Brannock has 703 employees."
    *   Consistent with statements about Brannock's employee count. No contradiction.

8.  **Analyze Statement (8):** "Kavo is located 774 km from the coast."
    *   Consistent with statements about Kavo's distance. No contradiction.

**Conclusion:**
Only Statements (1) and (6) contradict each other because they provide conflicting information about the founding year of Sefton (1441 vs. 1446). All other pairs of statements are mutually non-contradictory as they refer to distinct entities or attributes that could potentially differ without being logically inconsistent in this context.

Answer: **1, 6**
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 18798ms</summary>

```
To determine which two statements contradict each other, let's analyze the content of the statements:

1.  **(1)** Sefton was founded in **1441**.
2.  **(2)** Tessa Corp was founded in **1385**.
3.  **(3)** Dunmore produced **498 units** last year. (Fact/Observation)
4.  **(4)** Mirel was founded in **1885**.
5.  **(5)** Halvik is located **1876 km from the coast**. (Fact/Observation)
6.  **(6)** the company Sefton was founded in **1446**.
    *   *Contradiction*: Statement (1) says 1441, and Statement (6) says 1446. These are mutually exclusive facts about the same entity. This is a direct contradiction.
7.  **(7)** Brannock has **703 employees**. (Fact/Observation)
8.  **(8)** Kavo is located **774 km from the coast**. (Fact/Observation)

The only pair of statements that directly contradict each other are (1) and (6), as they provide conflicting dates for the founding year of Sefton. The other statements contain no conflicts; while some may be true or false in a real-world context, based on the provided text, there is no logical contradiction between them.

Answer: **1 6**
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 13254ms</summary>

```
To find the two contradictory statements, let's analyze them by comparing their claims:

1.  **Statement (1):** Sefton was founded in **1441**.
2.  **Statement (6):** The company Sefton was founded in **1446**.

*Analysis:* Statements (1) and (6) both refer to the founding year of Sefton, but they give different years (1441 vs. 1446). Since one must be true and the other cannot be, these two statements are contradictory.

Checking for other contradictions:
*   (2) vs (3): Different topics (founding date vs production volume), no direct contradiction in logic.
*   (4) vs others: No direct conflict with specific facts listed in other statements.
*   (5) vs (8): Different locations/distances, no logical conflict.
*   (7): No conflicting data.

Only the pair regarding Sefton's founding year contains a direct contradiction.

**Answer:** 1 and 6
```
</details>

## vote_2b · test-bug_find-507| · صح · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)


def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))


def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / new * 100

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `pct_change` · **الجواب:** `pct_change` · متحقق: None
- مراجعة القواعد: 0 ملاحظة
- 5 عينة + تصويت (2ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 838ms</summary>

```
pct_change
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 250ms</summary>

```
pct_change
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 264ms</summary>

```
pct_change
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 280ms</summary>

```
pct_change
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 298ms</summary>

```
pct_change
```
</details>

## vote_2b · test-math-504| · صح · تصنيف آلي D

**السؤال:**
```
A tank holds 30 liters. Pipe A adds 4 L/min and a leak removes 1 L/min. After 13 minutes, pipe B opens and adds 9 L/min (A and the leak continue). After how many minutes from the start will the tank hold 189 liters? Answer with a number.
```
**الصحيح:** `23` · **الجواب:** `### Step-by-Step Deduction

1.  **Analyze the flow rates:**
    *   **Pipe A:** Adds $4$ L/min.
    *   **Leak:** Removes $1$ L/min (net removal rate of $1$ L/min).
    *   **Pipe B:** Opens after 13 minutes, adds $9$ L/min.

2.  **Calculate the net flow rate during the first 13 minutes:**
    *   For the first 13 minutes, only Pipe A and the leak are active.
    *   Net rate = (Rate of A) - (Rate of Leak)
    *   Net rate = $4 \text{ L/min} - 1 \text{ L/min} = +3 \text{ L/min}$.

3.  **Calculate the amount of water added in the first 13 minutes:**
    *   Time elapsed ($t_1$) = 13 minutes.
  ` · متحقق: None
- 5 عينة + تصويت (231ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 45237ms</summary>

```
### Step-by-Step Deduction

1.  **Analyze the flow rates:**
    *   **Pipe A:** Adds $4$ L/min.
    *   **Leak:** Removes $1$ L/min (net removal rate of $1$ L/min).
    *   **Pipe B:** Opens after 13 minutes, adds $9$ L/min.

2.  **Calculate the net flow rate during the first 13 minutes:**
    *   For the first 13 minutes, only Pipe A and the leak are active.
    *   Net rate = (Rate of A) - (Rate of Leak)
    *   Net rate = $4 \text{ L/min} - 1 \text{ L/min} = +3 \text{ L/min}$.

3.  **Calculate the amount of water added in the first 13 minutes:**
    *   Time elapsed ($t_1$) = 13 minutes.
    *   Volume added ($V_1$) = Net rate $\times$ Time
    *   $V_1 = 3 \text{ L/min} \times 13 \text{ min} = 39 \text{ liters}$.

4.  **Determine the current volume in the tank:**
    *   Initial volume = $30$ liters.
    *   Volume after 13 minutes ($V_{start\_B}$) = Initial + Added
    *   $V_{start\_B} = 30 + 39 = 69 \text{ liters}$.

5.  **Analyze the flow rate after Pipe B opens:**
    *   Pipe A continues adding at $4$ L/min.
    *   The leak continues removing at $1$ L/min (rate is constant).
    *   Pipe B adds $9$ L/min.
    *   New Net rate = (Rate of A) + (Rate of B) - (Rate of Leak)
    *   New Net rate = $4 + 9 - 1 = 12 \text{ liters/min}$.

6.  **Set up the equation for total volume:**
    *   We want the total volume to reach $189$ liters.
    *   Let $x$ be the number of minutes Pipe B has been running.
    *   Total Volume = (Volume added in first phase) + (Volume added in second phase).
    *   $189 = 69 + (\text{New Net Rate} \times x)$

7.  **Solve for $x$:**
    *   $189 - 69 = 120$ liters remaining to be added.
    *   $120 = 12x$
    *   $x = \frac{120}{12}$
    *   $x = 10$ minutes.

8.  **Final Verification:**
    *   First 13 mins: Adds 39L, total 69L.
    *   Next 10 mins: Adds $10 \times 12 = 120$L, total $69 + 120 = 189$L.
    *   The calculation holds true.

### Final Conclusion

The tank will hold 189 liters after **10** minutes from the start of Pipe B's opening (or at the 23-minute mark from the very beginning).
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 63671ms</summary>

```
To solve this problem, we need to calculate the volume of water in the tank at different time intervals based on the rates given.

### Step 1: Analyze the Initial Period (0 to 13 minutes)
*   **Tank Capacity:** 30 liters.
*   **Pipe A Rate:** $+4$ L/min.
*   **Leak Rate:** $-1$ L/min.
*   **Net Rate ($R_A$):** $4 - 1 = +3$ L/min.

For the first 13 minutes, only Pipe A and the leak are active:
$$ \text{Volume}_1 = (\text{Rate}_A) \times (\text{Time}_1) $$
$$ \text{Volume}_1 = 3 \times 13 = 39 \text{ liters} $$

Since $39 > 30$, the tank overflows. We must account for the overflow from the very beginning of the first minute. The actual amount of water added by Pipe A is limited to the tank's capacity ($30$ liters).
*   **Water in Tank at $t=13$:** $30$ liters (full).

Now, let's determine the net rate during this overflow period:
*   Pipe A adds 4 L/min.
*   Leak removes 1 L/min.
*   Net addition = $+3$ L/min.
*   However, once the tank is full (at 0 minutes), no more water can enter unless we consider the "overflow" as a negative removal from the outside world to keep it at 30L. In this context, the rate of change for the internal volume when full is simply the leak removal:
    *   Net Rate = $-1$ L/min (since A adds 4 and Leak removes 1, net +3, but tank holds max 30).
    *   Wait, let's re-evaluate the "overflow" logic. Usually, in these problems, if $V > 30$, it implies an outflow equal to the excess rate until it hits 30.
    *   From $t=0$ to $t=13$:
        *   At $t=0$, Volume = 30.
        *   Net inflow rate = $4 - 1 = 3$.
        *   If the tank were infinite, volume would grow as $3t$.
        *   But it's capped at 30. So for any time interval where the calculated volume exceeds 30, we subtract 30 from that volume to get the actual increase in capacity.
        *   Actually, a simpler way is: The rate of change $\frac{dV}{dt}$ is $+3$ L/min when not full, and $-1$ L/min (leak only) when full? No, if Pipe A opens and overflows, the tank fills up to 30L. Any extra water just spills out at a rate equal to the excess pipe flow minus leak flow?
        *   Let's stick to the standard "capped volume" method:
            *   Start at $V=30$.
            *   Rate of addition = 4 L/min.
            *   Leak = -1 L/min.
            *   Net change in potential volume = +3 L/min.
            *   Since $V_{current} \le 30$, the actual increase $\Delta V$ over time $\Delta t$ is determined by how much it can add before hitting 30.
            *   At $t=0$, 
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 55147ms</summary>

```
To find the time when the tank holds 189 liters, we need to determine the total amount of water added to the tank and subtract the amount lost through the leak over the specific time intervals.

**Step 1: Calculate the net rate of filling when Pipe A is open.**
*   Rate of Pipe A ($R_A$) = $4$ L/min (filling)
*   Rate of Leak ($R_{leak}$) = $1$ L/min (removing)
*   Net rate while only A is open ($R_{total\_A}$) = $R_A - R_{leak} = 4 - 1 = 3$ L/min.

**Step 2: Calculate the amount of water added while Pipe A is running.**
*   Time Pipe A runs ($t_1$) = 13 minutes
*   Volume added by Pipe A ($V_A$) = $R_{total\_A} \times t_1 = 3 \text{ L/min} \times 13 \text{ min} = 39$ liters.

**Step 3: Calculate the total volume in the tank at the moment Pipe B opens.**
The problem states the tank holds 30 liters initially.
*   Initial Volume ($V_{start}$) = $30$ L.
*   Current Volume ($V_{now}$) = $V_{start} + V_A = 30 + 39 = 69$ liters.

**Step 4: Analyze the situation after Pipe B opens.**
*   Pipe B adds water at a rate of $9$ L/min.
*   The leak continues at $1$ L/min (as stated in the problem description).
*   Net rate while both A and B are open ($R_{total\_AB}$) = $R_A + R_B - R_{leak} = 4 + 9 - 1 = 12$ L/min.

**Step 5: Calculate how long Pipe B must run to reach the target volume.**
*   Target Volume ($V_{target}$) = $189$ liters.
*   Current Volume ($V_{now}$) = $69$ liters.
*   Volume needed to add ($\Delta V$) = $V_{target} - V_{now} = 189 - 69 = 120$ liters.
*   Net filling rate ($R_{net\_AB}$) = $12$ L/min.

**Step 6: Calculate the required time.**
*   Time ($t_2$) = $\frac{\Delta V}{R_{net\_AB}} = \frac{120 \text{ L}}{12 \text{ L/min}} = 10$ minutes.

So, Pipe B runs for 10 minutes. The total time from the start is $t_1 + t_2 = 13 + 10 = 23$ minutes.

**Verification:**
*   **Time 0 to 13 mins:**
    *   Net rate: $4 - 1 = 3$ L/min.
    *   Added: $3 \times 13 = 39$ L.
    *   Total: $30 + 39 = 69$ L.
*   **Time 13 mins to 23 mins (Pipe A still running, Pipe B added):**
    *   Net rate: $4 + 9 - 1 = 12$ L/min.
    *   Time elapsed: 10 mins.
    *   Added: $12 \times 10 = 120$ L.
    *   Total: $69 + 120 = 189$ L.

The tank holds 189 liters after 23 minutes.

23
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 35500ms</summary>

```
To find out after how many minutes from the start the tank will hold 189 liters, let's break down the problem into two stages based on when Pipe B opens.

**Stage 1: From $t = 0$ to $t = 13$ minutes (Before Pipe B opens)**
*   **Initial Volume**: $V_0 = 30$ liters.
*   **Net Rate**: Pipe A adds $4$ L/min and the leak removes $1$ L/min.
    *   Net rate = $4 - 1 = 3$ L/min.
*   **Duration**: $13$ minutes.

Calculate the volume added during this stage:
$$ \text{Volume}_1 = (\text{Initial Volume}) + (\text{Net Rate} \times \text{Time}) $$
$$ \text{Volume}_1 = 30 + (3 \times 13) $$
$$ \text{Volume}_1 = 30 + 39 = 69 \text{ liters} $$

So, at $t = 13$ minutes, the tank contains **69 liters**.

**Stage 2: From $t = 13$ to $t = x$ minutes (After Pipe B opens)**
*   **Current Volume**: $69$ liters.
*   **Pipe B Rate**: Adds $9$ L/min.
*   **Leak Rate**: Remains $-1$ L/min.
*   **Net Rate**: $9 - 1 = 8$ L/min.
*   **Target Volume**: $189$ liters.

Calculate the volume needed to reach the target from the current volume:
$$ \text{Volume}_2 = (\text{Target Volume}) - (\text{Current Volume}) $$
$$ \text{Volume}_2 = 189 - 69 = 120 \text{ liters} $$

Calculate the time required for this net addition:
$$ \text{Time}_2 = \frac{\text{Volume}_2}{\text{Net Rate}} $$
$$ \text{Time}_2 = \frac{120}{8} = 15 \text{ minutes} $$

**Total Time from Start**:
Add the duration of Stage 1 and Stage 2 to the total time elapsed.
$$ \text{Total Time} = 13 + 15 = 28 \text{ minutes} $$

The tank will hold 189 liters after **28** minutes from the start.
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 31621ms</summary>

```
To find the time when the tank holds exactly 189 liters, we need to calculate the net rate of liquid accumulation and compare it to the target volume.

**Step 1: Calculate the total amount of water in the tank after 13 minutes.**
*   **Volume added by Pipe A:** $4 \text{ L/min} \times 13 \text{ min} = 52 \text{ L}$
*   **Volume removed by Leak:** $1 \text{ L/min} \times 13 \text{ min} = 13 \text{ L}$
*   **Net volume added during the first 13 minutes:** $52 - 13 = 39 \text{ L}$

*   **Total volume in tank after 13 minutes:** $\text{Initial Volume} + \text{Net Added}$
    $$V_{13} = 30 \text{ L} + 39 \text{ L} = 69 \text{ L}$$

**Step 2: Calculate the net rate of water addition after Pipe B opens.**
*   **Rate from Pipe A:** $+4 \text{ L/min}$ (continues)
*   **Rate from Leak:** $-1 \text{ L/min}$ (continues)
*   **Rate from Pipe B:** $+9 \text{ L/min}$ (opened at $t=13$)

*   **Net rate after 13 minutes:** $4 - 1 + 9 = 12 \text{ L/min}$

**Step 3: Determine the time required to reach 189 liters from the 13-minute mark.**
Let $t$ be the additional time in minutes. The total volume at time $t$ will be:
$$V_{total} = V_{13} + (\text{Net Rate}) \times t$$

Substitute the known values:
$$189 = 69 + 12t$$

**Step 4: Solve for $t$.**
$$189 - 69 = 12t$$
$$120 = 12t$$
$$t = \frac{120}{12}$$
$$t = 10$$

So, 10 minutes after the first 13 minutes (or 23 minutes total), the tank will hold 189 liters.

**Answer:**
23
```
</details>

## vote_2b · test-bug_fix-503| · صح · تصنيف آلي D

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def is_leap(y):
    """Gregorian leap year."""
    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)

Return the corrected function as a Python code block.
```
**الصحيح:** `def is_leap(y):
    """Gregorian leap year."""
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
` · **الجواب:** `def is_leap(y):
    """
    Determine if a given year is a leap year according to the Gregorian calendar rules:
    - A year is a leap year if it is divisible by 4, except for years that are divisible by 100.
    - Unless it is also divisible by 400.
    """
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)` · متحقق: None
- 5 عينة + تصويت (30ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 6730ms</summary>

```
def is_leap(y):
    """
    Determine if a given year is a leap year according to the Gregorian calendar rules:
    - A year is a leap year if it is divisible by 4, except for years that are divisible by 100.
    - Unless it is also divisible by 400.
    """
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 3480ms</summary>

```
```python
def is_leap(y):
    """Check if year y is a leap year according to the Gregorian calendar."""
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
```
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 7054ms</summary>

```
```python
def is_leap(y):
    """Check if a given year is a leap year."""
    # A year is a leap year if:
    # 1. It is divisible by 4, and
    # 2. Unless it is divisible by 100, or
    # 3. It is also divisible by 400.
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
```
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 6554ms</summary>

```
```python
def is_leap(y):
    """Check if a year is a leap year according to the Gregorian calendar."""
    # A year is a leap year if:
    # - It is divisible by 4, AND
    # - (It is NOT divisible by 100, OR it IS divisible by 400)
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
```
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 6452ms</summary>

```
```python
def is_leap(y):
    """Check if a year is a leap year."""
    # A year is a leap year if:
    # - It's divisible by 4, and
    # - If it's not divisible by 100, or if it is divisible by 400.
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
```
```
</details>

## vote_2b · test-logic-503| · صح · تصنيف آلي D

**السؤال:**
```
Five people. Facts:
Maya is taller than Rami.
Rami is taller than Tariq.
Maya is taller than Lina.
Lina is shorter than Tariq.
Huda is taller than Maya.
Rami is taller than Lina.
Who is the 4th tallest? Answer with the name only.
```
**الصحيح:** `Tariq` · **الجواب:** `Tariq` · متحقق: None
- 5 عينة + تصويت (2ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 732ms</summary>

```
Sahar
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 294ms</summary>

```
Tariq
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 301ms</summary>

```
Tariq
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 247ms</summary>

```
Huda
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 270ms</summary>

```
Tariq
```
</details>

## vote_2b · test-planning-501| · صح · تصنيف آلي D

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
G: 5 days, after D, F
E: 9 days, after B
F: 1 days, after A, D
D: 4 days, after B
B: 4 days, after nothing
C: 7 days, after nothing
A: 8 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `14` · **الجواب:** `To find the minimum number of days to finish the whole project, we need to determine the critical path (the longest sequence of dependent tasks) through the network diagram. We will calculate the earliest start and finish times for each task relative to the project's start at Day 0.

**Step 1: Analyze Task Dependencies and Durations**
*   **G**: Depends on D, F. Duration: 5 days.
*   **E**: Depends on B. Duration: 9 days.
*   **F**: Depends on A, D. Duration: 1 day.
*   **D**: Depends on B. Duration: 4 days.
*   **B**: No dependencies. Duration: 4 days.
*   **C**: No dependencies. Duration: 7 ` · متحقق: None
- 5 عينة + تصويت (206ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 701ms</summary>

```
82
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 44396ms</summary>

```
To find the minimum number of days to finish the whole project, we need to determine the critical path (the longest sequence of dependent tasks) through the network diagram. We will calculate the earliest start and finish times for each task relative to the project's start at Day 0.

**Step 1: Analyze Task Dependencies and Durations**
*   **G**: Depends on D, F. Duration: 5 days.
*   **E**: Depends on B. Duration: 9 days.
*   **F**: Depends on A, D. Duration: 1 day.
*   **D**: Depends on B. Duration: 4 days.
*   **B**: No dependencies. Duration: 4 days.
*   **C**: No dependencies. Duration: 7 days.
*   **A**: No dependencies. Duration: 8 days.

**Step 2: Calculate Earliest Completion Times (Forward Pass)**

Let's compute the finish time for each task based on its predecessors:

1.  **Task B**: Starts Day 0. Finish = $0 + 4 = \mathbf{4}$.
2.  **Task A**: No dependencies. Starts Day 0. Finish = $0 + 8 = \mathbf{8}$.
3.  **Task D**: Depends on B (Finish at 4). Starts Day 4. Finish = $4 + 4 = \mathbf{8}$.
4.  **Task C**: No dependencies. Starts Day 0. Finish = $0 + 7 = \mathbf{7}$.
5.  **Task F**: Depends on A (Finish at 8) and D (Finish at 8). Both complete at 8. Starts Day 8. Finish = $8 + 1 = \mathbf{9}$.
6.  **Task G**: Depends on D (Finish at 8) and F (Finish at 9). The latest predecessor is F (Time 9). Starts Day 9. Finish = $9 + 5 = \mathbf{14}$.
7.  **Task E**: Depends on B (Finish at 4). Starts Day 4. Finish = $4 + 9 = \mathbf{13}$.

**Step 3: Identify the Critical Path**
The project finishes when the last task in the chain is completed. Let's compare the finish times of the key tasks:
*   Task G finishes at **14**.
*   Task E finishes at **13**.
*   Task F finishes at **9**.
*   Other tasks (C, D, B, A) finish earlier.

The longest duration path determines the total project time. The critical path is:
**A $\rightarrow$ D $\rightarrow$ F $\rightarrow$ G**
Calculation: $8 \text{ (A)} + 4 \text{ (D)} + 1 \text{ (F)} + 5 \text{ (G)} = 18$.

*Note on Task B*: Although B starts at 0 and E finishes at 13, it is not a bottleneck because the path through A-D-F-G takes longer. Even if we added B to the path, $4+9=13$, which is less than 18.
*Note on Task C*: Starts at 0, finishes at 7. Not critical.

**Conclusion**
The latest task to complete is G on Day 14.

Answer: 14
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 59034ms</summary>

```
To find the minimum number of days to finish the project, we need to calculate the latest possible start time for each task and determine when they all complete. Since there are unlimited workers, tasks can run in parallel as long as their dependencies are met.

Let's break down the dependencies and calculate the duration from scratch. We will denote "Start" as $S$ and "Finish" (and thus completion) as $F$.

**Tasks with 0 dependencies (can start immediately):**
*   **C**: 7 days
    *   Start: Day 1 (or effectively Day 0 if counting elapsed time, but let's track calendar dates where Day 1 is the first day). Let's use a timeline approach.
    *   Completion Date: End of Day 7 = **Day 7**

*   **A**: 8 days
    *   Start: Day 1
    *   Completion Date: End of Day 8 = **Day 8**

**Tasks with dependencies:**
Now we look at tasks that depend on C or A. Both are completed by Day 8. So, any task depending on them can start on Day 9.

*   **D**: Depends on B
    *   Dependencies: None (B is not a dependency for D). Wait, let's re-read the prompt carefully: "D: 4 days, after B". This means **D depends on B**.
    *   To start D, B must finish.
    *   When does B finish? B has 0 dependencies. So B finishes at Day 4.
    *   Therefore, D can start on Day 5.
    *   Completion Date: Start (Day 5) + Duration (4 days) = **Day 8**.
    *   *Correction on logic*: If a task takes 4 days starting on the 5th day (Day 5, 6, 7, 8), it finishes at the end of Day 8.

*   **E**: Depends on B and F? No, prompt says "after B". Wait, let's re-read carefully.
    *   Prompt: "E: 9 days, after B"
    *   Is E dependent on B only? The list says "G: ... after D, F", "E: ... after B", "F: ... after A, D".
    *   Okay, so **E depends on B**.
    *   When does E start? After B finishes.
    *   B finishes at Day 4 (0 days duration).
    *   So E can start on Day 5.
    *   Completion Date: Start (Day 5) + Duration (9 days) = **Day 13**.

*   **G**: Depends on D and F? Prompt: "G: 5 days, after D, F". This means G depends on **both** D and F finishing.
    *   We need the latest finish date of its dependencies to determine when it can start.
    *   Dependency 1: **D**. Duration: 4 days. Start (Day 5) -> Finish Day 8.
    *   Dependency 2: **F**. Duration: 1 day. Start (after A and D). Let's check F first.
        *   **F**: Depends on A and D.
        *   When does F start? After max(Finish(A), Finish(D)).
            *   A finishes Day 8.
            *   D finishes Day 8.
        *   S
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 60938ms</summary>

```
To find the minimum number of days to finish the project, we need to calculate the **Critical Path**. The Critical Path is the longest path through the dependency graph, as it determines the total duration of the project. Tasks on this path cannot be delayed without delaying the entire project.

Let's analyze the dependencies and durations:

1.  **Identify Start Nodes (No dependencies):**
    *   **C**: 7 days
    *   **A**: 8 days

2.  **Analyze Branching Paths:**

    *   **Path via B, D, F:**
        *   **B**: Starts immediately. Duration = 4 days.
        *   From B:
            *   Can start **D** (requires B). Duration from B = 4 + 4 = 8 days.
            *   From D:
                *   Can start **F** (requires B, D). Duration from start of D to F = 4 + 1 = 5 days.
                *   Total time for this sub-branch: $4 (\text{B}) + 4 (\text{D}) + 1 (\text{F}) = 9$ days.
            *   Can start **E** (requires B). Duration from B to E = 4 + 9 = 13 days.

    *   **Path via A, F:**
        *   Wait, let's re-read the dependency for F: "F: 1 days, after A, D".
        *   Let's trace the specific paths starting from A.
        *   From A (8 days):
            *   Can start **F** (requires A). Duration = $8 + 1 = 9$ days.

    *   **Path via C:**
        *   Starts immediately. Duration = 7 days.
        *   From C, can start **F**? No, F requires A or D. C has no dependencies other than nothing (implicitly), so C does not depend on A or D. Therefore, the path from C cannot extend to F directly in a single linear chain without going back to A/D? No, let's look at the graph structure again.
        *   Dependencies:
            *   A: None
            *   B: None
            *   C: None
            *   D: Depends on B
            *   E: Depends on B
            *   F: Depends on A and D
            *   G: Depends on D and F

    Let's reconstruct the logic flow carefully.

    **Step 1: Determine the earliest start time for each task based on predecessors.**

    *   **Start Points:** A, B, C (Duration 0 at start).
    *   **Task A**: Finish = Start + 8 = **8**.
        *   Can start F? Yes.
    *   **Task B**: Finish = Start + 4 = **4** (Start time 0).
        *   Can start D, E? Yes.
    *   **Task C**: Finish = Start + 7 = **7** (Start time 0).
        *   Can start F? No (F needs A and D).

    **Step 2: Calculate Finish Times for dependent tasks.**

    *   **From Task B (Finish at 4):**
        *   **Task D**: Depends on B. Finish = $4 + 4 = \ma
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 41047ms</summary>

```
To find the minimum number of days to finish the whole project, we need to determine the **Critical Path**. The critical path consists of the sequence of tasks that has the longest total duration. If any task on this path is delayed, the entire project will be delayed. Since there are unlimited workers, tasks can run in parallel as long as their dependencies are met.

Let's calculate the finish time for each activity based on its predecessors:

1.  **Activity B (4 days)**: No dependencies.
    *   Finish Time = 0 + 4 = **4 days**.
2.  **Activity C (7 days)**: No dependencies.
    *   Finish Time = 0 + 7 = **7 days**.
3.  **Activity A (8 days)**: No dependencies.
    *   Finish Time = 0 + 8 = **8 days**.
4.  **Activity D (4 days)**: Depends on B.
    *   Start after B finishes (Day 4).
    *   Finish Time = 4 + 4 = **8 days**.
5.  **Activity F (1 day)**: Depends on A and D.
    *   Must wait for both A and D to finish. The latest of A or D is $\max(8, 8) = 8$.
    *   Start after max(A, D).
    *   Finish Time = $8 + 1 = \mathbf{9}$ **days**.
6.  **Activity E (9 days)**: Depends on B.
    *   Must wait for B to finish (Day 4).
    *   Start after B finishes.
    *   Finish Time = $4 + 9 = \mathbf{13}$ **days**.
7.  **Activity G (5 days)**: Depends on D and F.
    *   Must wait for both D and F to finish. The latest of D or F is $\max(8, 9) = 9$.
    *   Start after max(D, F).
    *   Finish Time = $9 + 5 = \mathbf{14}$ **days**.

**Verification of Dependencies:**
*   G depends on D and F. Max(D,F) = 9. G starts at 9, ends at 14. Correct.
*   E depends on B. B finished at 4. E starts at 4, ends at 4+9=13. Correct.

**Comparison:**
*   Path A -> F -> G: $8 + 1 + 5 = 14$ days.
*   Path B -> E: $4 + 9 = 13$ days.
*   Path C: $7$ days.

The longest path determines the minimum time required to complete the project.

**Calculation Summary:**
*   Finish A: 8
*   Start F (after A): Day 8
*   Finish F: $8 + 1 = 9$
*   Start G (after max(D, F)): Day 9
*   Finish G: $9 + 5 = 14$

The minimum number of days to finish the whole project is 14.

14
```
</details>

## vote_2b · test-bug_find-502| · صح · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def last_n(xs, n):
    """The last n items of xs (n >= 1)."""
    return xs[-n:]


def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)


def dedupe(xs):
    """Remove duplicates, keep first occurrence order."""
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
        out.append(x)
    return out

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `dedupe` · **الجواب:** `dedupe` · متحقق: None
- مراجعة القواعد: 0 ملاحظة
- 5 عينة + تصويت (2ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 979ms</summary>

```
def mean(xs)
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 210ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 210ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 204ms</summary>

```
last_n
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 217ms</summary>

```
dedupe
```
</details>

## vote_2b · test-research-500| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S1] City Records Office (official register): The tamar archive holds 517 documents.
[S6] Anonymous forum post: pretty sure the Tamar archive holds 523 documents lol
[S3] Travel blog 'Wanderlust': Fun fact: the Tamar archive holds 521 documents!
[S5] University engineering report (peer-reviewed): Our measurements confirm the Tamar archive holds 517 documents.
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Tamar archive holds 521 documents.
[S2] National Heritage Survey 2019: According to the survey, the Tamar archive holds 517 documents.

Question: what is the correct value for: the Tamar archive holds ... (documents)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `517; S1,S2,S5` · **الجواب:** `VALUE: 517; sources: [S2], [S5]` · متحقق: None
- 5 عينة + تصويت (6ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 2203ms</summary>

```
VALUE: 517; sources: [S1], [S5], [S2]
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 1021ms</summary>

```
VALUE: 517; sources: [S2], [S5]
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 1260ms</summary>

```
VALUE: 517; sources: [S1], [S5], [S2]
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 888ms</summary>

```
VALUE; sources: S2, S1, S5.
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 1101ms</summary>

```
VALUE: 517; sources: [S2], [S5]
```
</details>

## vote_2b · test-bug_find-503| · صح · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)


def dedupe(xs):
    """Remove duplicates, keep first occurrence order."""
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
        out.append(x)
    return out


def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `dedupe` · **الجواب:** `dedupe` · متحقق: None
- مراجعة القواعد: 0 ملاحظة
- 5 عينة + تصويت (2ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 1044ms</summary>

```
def mean(xs)
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 207ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 236ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 203ms</summary>

```
dedupe
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 222ms</summary>

```
dedupe
```
</details>

## vote_2b · test-logic-506| · صح · تصنيف آلي D

**السؤال:**
```
Five people. Facts:
Sara is taller than Dana.
Dana is taller than Ziad.
Rami is taller than Tariq.
Sara is taller than Tariq.
Rami is shorter than Ziad.
Sara is taller than Rami.
Who is the 3rd tallest? Answer with the name only.
```
**الصحيح:** `Ziad` · **الجواب:** `Ziad` · متحقق: None
- 5 عينة + تصويت (78ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 18293ms</summary>

```
Based on the provided facts, let's organize the people from tallest to shortest:

1.  **Sara** is explicitly stated as the tallest (she is taller than Dana, Tariq, and Rami).
2.  **Dana** is taller than Ziad, but we need to compare her against Sara and Rami first. Since she is shorter than Sara, she must be between Sara and the others lower than her.
3.  **Ziad** is shorter than Dana.
4.  **Rami** is shorter than Tariq and shorter than Ziad.

Let's trace the order:
*   **1st Tallest:** Sara (Taller than Dana, Rami, Tariq)
*   **2nd Tallest:** Dana (Shorter than Sara, Taller than Ziad)
*   **3rd Tallest:** We need to compare Dana, Ziad, and Rami.
    *   We know Dana > Ziad.
    *   We know Rami < Tariq. Wait, let's re-evaluate the chain for Rami vs Ziad.
    *   Fact: "Rami is shorter than Ziad." So **Ziad > Rami**.
    *   Fact: "Dana is taller than Ziad." So **Dana > Ziad**.
    *   Combining these: **Sara > Dana > Ziad > Rami**.

The order from tallest to shortest is: Sara, Dana, Ziad, Rami.

Therefore, the 3rd tallest person is **Ziad**.
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 206ms</summary>

```
Ziad
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 198ms</summary>

```
Ziad
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 58924ms</summary>

```
To find the 3rd tallest person, let's order the people from shortest to tallest based on the facts:

1.  **Tariq** (Shortest) - Fact: "Rami is taller than Tariq" and "Rami is shorter than Ziad". No one is mentioned as being shorter than Tariq.
2.  **Tariq**: Wait, let's re-read carefully.
    *   Rami > Tariq (Rami is taller)
    *   Rami < Ziad (Ziad is taller) -> Implies: Tariq < Rami < Ziad.
    *   Sara > Dana
    *   Sara > Tariq
    *   Sara > Rami

Let's assemble the full chain. We know **Tariq** is shorter than **Rami**. We know **Rami** is shorter than **Ziad**. So, **Ziad** is taller than Rami. This gives us a group: **Tariq < Rami < Ziad**.

Now let's look at Sara and Dana relative to this group.
*   Sara > Tariq (Sara is taller than Tariq). Since Tariq is already the shortest in our established chain, Sara must be somewhere above Tariq.
*   Sara > Rami (Sara is taller than Rami).
*   Therefore, the order between Sara, Dana, and Ziad needs checking against each other.

Let's look at the remaining comparisons:
1.  **Sara is taller than Dana**. -> Order: Dana < Sara.
2.  **Dana is taller than Ziad**. -> Order: Dana > Ziad.

Now we have two groups of relative height:
*   Group A: Tariq < Rami < Ziad (from the given facts about Rami and Ziad).
*   Group B: Dana < Sara.

Let's combine them. We know **Dana** is taller than **Ziad**. And we know **Sara** is taller than both **Tariq** and **Rami**.

Let's try to place everyone in a single line (Shortest to Tallest):
1.  **Tariq**: Shortest. No one claims to be shorter.
2.  **Rami**: Taller than Tariq, shorter than Ziad. So Rami is below the group {Ziad, Sara, Dana}.
3.  Now consider **Sara** vs **Dana**. We know **Sara > Dana**. Also we know **Sara > Tariq**, **Sara > Rami**.
    *   Since **Dana < Sara**, and we established **Tariq < Rami**, we need to determine if Dana is taller or shorter than Ziad.
    *   Fact: "Dana is taller than Ziad".
    *   So, Ziad is the shortest of the three (Tariq, Rami, Ziad) and Dana is above him.
    *   What about Sara? Is Sara taller than Dana? Yes. Is Sara taller than Tariq/Rami/Ziad? Yes.
    *   Is there a specific comparison between Dana and the rest? We have:
        *   Tariq (lowest)
        *   Rami (above Tariq, below Ziad)
        *   **Ziad** (above Rami, but lower than Dana) -> Wait, if Dana > Ziad, then Ziad is not the tallest.
    *   Let's re-evaluate the middle.

Current confirmed rankings:
*   Tariq < Rami
*   Rami < Ziad
*   Dana < Sara
*   Tariq < 
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 200ms</summary>

```
Ziad
```
</details>

## vote_2b · test-planning-507| · صح · تصنيف آلي D

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
E: 2 days, after nothing
A: 9 days, after nothing
B: 4 days, after nothing
C: 9 days, after nothing
D: 6 days, after B, C
F: 7 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `15` · **الجواب:** `To find the minimum number of days to finish the whole project, we need to calculate the critical path (the longest sequence of dependent tasks from start to finish). The total time is determined by the task that takes the most time and is preceded by other tasks.

Here is the breakdown of each task:
*   **Task E**: 2 days, depends on nothing (Starts at Day 0).
*   **Task A**: 9 days, depends on nothing (Starts at Day 0).
*   **Task B**: 4 days, depends on nothing (Starts at Day 0).
*   **Task C**: 9 days, depends on nothing (Starts at Day 0).
*   **Task D**: 6 days, depends on B and C.

Now, ` · متحقق: None
- 5 عينة + تصويت (168ث)

<details><summary>LLM · single_call · None · qwen3.5:2b · 600ms</summary>

```
8
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 59572ms</summary>

```
To find the minimum number of days to finish the project, we need to determine the critical path (the longest sequence of dependent tasks). The rule states that a task can only start after all its dependencies are finished, and workers are unlimited (so time is limited solely by task durations).

Here is the breakdown of the tasks:
*   **Task E**: 2 days (No dependencies) $\rightarrow$ Start Day: 0, Finish Day: $2-1=1$
*   **Task A**: 9 days (No dependencies) $\rightarrow$ Start Day: 0, Finish Day: $9-1=8$
*   **Task B**: 4 days (No dependencies) $\rightarrow$ Start Day: 0, Finish Day: $4-1=3$
*   **Task C**: 9 days (No dependencies) $\rightarrow$ Start Day: 0, Finish Day: $9-1=8$
*   **Task D**: 6 days (Depends on B and C)
    *   Dependencies check:
        *   B finished on day 3.
        *   C finished on day 8.
    *   Since D depends on both, it can only start after the later of the two finishes. The latest finish time is Day 8 (from Task C).
    *   Start Day for D: $8 + 1 = 9$
    *   Finish Day for D: $9 + 6 - 1 = 14$

**Step-by-step Calculation:**
1.  **E** finishes on day $2$.
2.  **A** finishes on day $9$.
3.  **B** finishes on day $4$.
4.  **C** finishes on day $9$.
5.  **D** depends on B (finished day 4) and C (finished day 9). Therefore, D starts on day 10 (after day 9) and finishes on day $10 + 6 - 1 = 15$.

Let's verify the logic with a Gantt chart timeline:
*   **Day 1**: Task E (2 days total) -> *Ends at Day 2*
*   **Day 3**: Task B (4 days total) -> *Ends at Day 4*
*   **Day 5-8**: Task A (9 days total) -> *Ends at Day 9*
*   **Day 9-10**: Task C (9 days total) -> *Ends at Day 10*? Wait, let's recount carefully.

**Recounting with strict "Finish Day" logic:**
Let $F_t$ be the day a task finishes.
*   $E$: Duration 2. Finishes on day $2$.
*   $A$: Duration 9. Finishes on day $9$.
*   $B$: Duration 4. Finishes on day $4$.
*   $C$: Duration 9. Finishes on day $9$.
*   $D$: Duration 6. Dependencies: B, C. Must finish after $\max(F_B, F_C) = \max(4, 9) = 9$.
    *   Starts after day 9 (so earliest start is Day 10).
    *   Finishes on Day $10 + 6 - 1 = 15$.

Is there any other path?
Path 1: E -> A -> ...
Path 2: E -> B -> D
Path 3: E -> C -> D

Since D depends on both B and C, the entire project cannot finish until D is complete. The completion date of D is determined by the latest start time among its dependencies.
Start Time of D = $\max(\text{Finish Time of B}, \text{Finish Time of C}) + 1$.
Finish Time of D = Start Time of D + Duration o
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 25590ms</summary>

```
To find the minimum number of days to finish the whole project, we need to calculate the critical path (the longest sequence of dependent tasks from start to finish). The total time is determined by the task that takes the most time and is preceded by other tasks.

Here is the breakdown of each task:
*   **Task E**: 2 days, depends on nothing (Starts at Day 0).
*   **Task A**: 9 days, depends on nothing (Starts at Day 0).
*   **Task B**: 4 days, depends on nothing (Starts at Day 0).
*   **Task C**: 9 days, depends on nothing (Starts at Day 0).
*   **Task D**: 6 days, depends on B and C.

Now, let's determine the finish time for each task based on dependencies:
1.  **Task E finishes**: $0 + 2 = \text{Day } 2$.
2.  **Task A finishes**: $0 + 9 = \text{Day } 9$.
3.  **Task B finishes**: $0 + 4 = \text{Day } 4$.
4.  **Task C finishes**: $0 + 9 = \text{Day } 9$.
5.  **Task D starts**: Can only start when its dependencies (B and C) finish. Since both finish on Day 9, Task D can start on Day 9.
    *   Task D duration: 6 days.
    *   Task D finishes: $9 + 6 = \text{Day } 15$.

Comparing the final completion dates:
*   Project E: Day 2
*   Project A: Day 9
*   Project B: Day 4
*   Project C: Day 9
*   **Project D**: Day 15

The project cannot finish until all tasks are complete. The latest task to finish is Task D, which finishes on Day 15.

Answer: 15
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 26124ms</summary>

```
To find the minimum number of days to finish the whole project, we need to determine the **critical path** (the longest sequence of dependent tasks), as the project cannot finish until all tasks on this path are complete.

Here is the breakdown of the dependencies and durations:

1.  **Task A**: Starts immediately, takes **9 days**.
2.  **Task B**: Depends on nothing, starts immediately, takes **4 days**.
3.  **Task C**: Depends on nothing, starts immediately, takes **9 days**.
4.  **Task D**: Depends on **B** and **C**. Since both must finish before D can start:
    *   Start time for D = $\max(\text{Finish B}, \text{Finish C})$
    *   Finish time for D = $\max(9, 10) + 6 = 15$.

Now let's trace the potential end dates of all tasks (Start Time + Duration):
*   **Task A**: $0 + 9 = 9$ days.
*   **Task B**: $0 + 4 = 4$ days.
*   **Task C**: $0 + 9 = 9$ days.
*   **Task D**: Depends on B and C. Must wait for $\max(4, 9) + 6 = 15$ days.

The project finishes when all tasks are done. The latest the project can finish is determined by Task D:
$$ \text{Total Time} = \max(\text{Time for A}, \text{Time for B}, \text{Time for C}, \text{Time for D}) $$
$$ \text{Total Time} = \max(9, 4, 9, 15) = 15 \text{ days} $$

The critical path is: **B $\rightarrow$ D $\rightarrow$ C** (or equivalently, since A and D are independent after their starts, the longest path is B then D then C). Note that A can run in parallel with the other branches.

Minimum number of days: 15
```
</details>

<details><summary>LLM · single_call · None · qwen3.5:2b · 56305ms</summary>

```
To find the minimum number of days to finish the project, we need to determine the longest path (critical path) through the dependencies and calculate the completion time for that path.

**1. Analyze the Task Dependencies:**
*   **Task E**: Starts immediately (after nothing). Duration: 2 days.
*   **Task A**: Starts immediately (after nothing). Duration: 9 days.
*   **Task B**: Starts immediately (after nothing). Duration: 4 days.
*   **Task C**: Starts immediately (after nothing). Duration: 9 days.
*   **Task D**: Depends on **B** and **C**. It cannot start until both B and C are finished.

**2. Determine the Finish Time for Task D:**
Since D depends on B and C, it must wait for the latest of these two to finish.
*   Finish time of B = Duration of B = 4 days.
*   Finish time of C = Duration of C = 9 days.
*   Therefore, the earliest start time for D is max(Finish B, Finish C) = max(4, 9) = 9 days.
*   Duration of D = 6 days.
*   **Total finish time for Task D** = 9 (earliest start) + 6 = **15 days**.

**3. Calculate the Critical Path:**
We need to find the longest path from the start node to any end node, as the project finishes when all tasks are done.
Let's trace the potential paths:
*   Path E -> ...: Ends at E (2 + 0 = 2 days).
*   Path A -> ...: Ends at A (9 + 0 = 9 days).
*   Path B -> D -> ...: Ends at D (4 + 6 = 10 days).
*   Path C -> D -> ...: Ends at D (9 + 6 = 15 days).

Let's check if there are other paths connecting these nodes.
The only dependency listed is D depends on B and C. There are no dependencies involving A or E feeding into D, nor any tasks that finish after D to extend the timeline further (other than potentially a task not listed in the prompt, but we must assume the list provided contains all tasks).
Wait, let's re-read carefully: "E, A, B, C...". Are there other unlisted tasks? The problem statement lists specific letters E, A, B, C, D. It implies these are the only tasks to complete. Since none of the listed tasks (except D) depend on others that would create a longer chain after D, the maximum duration is determined by the longest branch ending in one of these nodes.

Let's re-evaluate the paths based strictly on the provided text:
*   Start -> E (ends Day 2)
*   Start -> A (ends Day 9)
*   Start -> B (ends Day 4)
*   Start -> C (ends Day 9)
*   Start -> D (depends on B, C).
    *   Earliest start for D: After max(End of B, End of C) = max(4, 9) = Day 9.
    *   Completion time of D: 9 + 6 = Day 15.

Are there any paths like
```
</details>

## baseline_current · test-research-505| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Tamar archive holds 98 documents.
[S6] Anonymous forum post: pretty sure the Tamar archive holds 83 documents lol
[S1] City Records Office (official register): The tamar archive holds 94 documents.
[S3] Travel blog 'Wanderlust': Fun fact: the Tamar archive holds 98 documents!
[S5] University engineering report (peer-reviewed): Our measurements confirm the Tamar archive holds 94 documents.
[S2] National Heritage Survey 2019: According to the survey, the Tamar archive holds 94 documents.

Question: what is the correct value for: the Tamar archive holds ... (documents)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `94; S1,S2,S5` · **الجواب:** `VALUE: 94; sources: S1, S5, S2` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## baseline_current · learn_b-bizdays-955|b · صح · تصنيف آلي D

**السؤال:**
```
Orders ship on the company's standard delivery schedule. An order placed on Tuesday has a delivery time of 5 days. On which weekday does it arrive? Answer with the weekday only.
```
**الصحيح:** `Tuesday` · **الجواب:** `Tuesday + 5 days = Thursday.` · متحقق: None
- استدعاء واحد للنموذج (0ث)

## baseline_current · test-bug_fix-501| · صح · تصنيف آلي D

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x >= 0)

Return the corrected function as a Python code block.
```
**الصحيح:** `def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x > 0)
` · **الجواب:** ````python
def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x > 0)
```` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## baseline_current · test-research-506| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S1] City Records Office (official register): The orin canal is 94 km long.
[S2] National Heritage Survey 2019: According to the survey, the Orin canal is 94 km long.
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Orin canal is 91 km long.
[S6] Anonymous forum post: pretty sure the Orin canal is 100 km long lol
[S3] Travel blog 'Wanderlust': Fun fact: the Orin canal is 91 km long!
[S5] University engineering report (peer-reviewed): Our measurements confirm the Orin canal is 94 km long.

Question: what is the correct value for: the Orin canal is ... (km long)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `94; S1,S2,S5` · **الجواب:** `VALUE: 94; sources: S1, S2, S5` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## baseline_current · test-planning-504| · صح · تصنيف آلي D

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
D: 9 days, after A, C
F: 2 days, after nothing
B: 6 days, after nothing
E: 1 days, after nothing
G: 4 days, after B
C: 7 days, after A, B
A: 2 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `22` · **الجواب:** `To find the minimum number of days to finish the project, we need to determine the longest path in a dependency graph. This is equivalent to finding the maximum of the durations of all possible independent chains of tasks.

Let's analyze the dependencies and calculate the longest path for each task:

1.  **Task A**: Depends on nothing.
    *   Duration: 2 days.
    *   Can start immediately.

2.  **Task B**: Depends on nothing.
    *   Duration: 6 days.
    *   Can start immediately.

3.  **Task C**: Depends on A and B.
    *   Duration: 7 days.
    *   Can start after A finishes (2 days) and ` · متحقق: None
- استدعاء واحد للنموذج (51ث)

## baseline_current · test-research-500| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S1] City Records Office (official register): The tamar archive holds 517 documents.
[S6] Anonymous forum post: pretty sure the Tamar archive holds 523 documents lol
[S3] Travel blog 'Wanderlust': Fun fact: the Tamar archive holds 521 documents!
[S5] University engineering report (peer-reviewed): Our measurements confirm the Tamar archive holds 517 documents.
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Tamar archive holds 521 documents.
[S2] National Heritage Survey 2019: According to the survey, the Tamar archive holds 517 documents.

Question: what is the correct value for: the Tamar archive holds ... (documents)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `517; S1,S2,S5` · **الجواب:** `VALUE: 517; sources: S1, S5` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## baseline_current · test-bug_fix-500| · صح · تصنيف آلي D

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return min(lo, max(hi, x))

Return the corrected function as a Python code block.
```
**الصحيح:** `def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
` · **الجواب:** ````python
def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))
```` · متحقق: None
- استدعاء واحد للنموذج (2ث)

## baseline_current · test-logic-506| · صح · تصنيف آلي D

**السؤال:**
```
Five people. Facts:
Sara is taller than Dana.
Dana is taller than Ziad.
Rami is taller than Tariq.
Sara is taller than Tariq.
Rami is shorter than Ziad.
Sara is taller than Rami.
Who is the 3rd tallest? Answer with the name only.
```
**الصحيح:** `Ziad` · **الجواب:** `Ziad` · متحقق: None
- استدعاء واحد للنموذج (0ث)

## baseline_current · test-bug_find-503| · صح · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def mean(xs):
    """Average of a non-empty list."""
    return sum(xs) / len(xs)


def dedupe(xs):
    """Remove duplicates, keep first occurrence order."""
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
        out.append(x)
    return out


def clamp(x, lo, hi):
    """Limit x to the range [lo, hi]."""
    return max(lo, min(hi, x))

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `dedupe` · **الجواب:** `dedupe` · متحقق: None
- مراجعة القواعد: 0 ملاحظة
- استدعاء واحد للنموذج (1ث)

## baseline_current · test-research-502| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Lusk library has 654 rooms.
[S5] University engineering report (peer-reviewed): Our measurements confirm the Lusk library has 657 rooms.
[S3] Travel blog 'Wanderlust': Fun fact: the Lusk library has 654 rooms!
[S1] City Records Office (official register): The lusk library has 657 rooms.
[S2] National Heritage Survey 2019: According to the survey, the Lusk library has 657 rooms.
[S6] Anonymous forum post: pretty sure the Lusk library has 663 rooms lol

Question: what is the correct value for: the Lusk library has ... (rooms)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `657; S1,S2,S5` · **الجواب:** `VALUE: 657; sources: S1, S2, S5` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## baseline_current · test-research-507| · صح · تصنيف آلي D

**السؤال:**
```
Sources:
[S1] City Records Office (official register): The kesh observatory was founded in 1919.
[S5] University engineering report (peer-reviewed): Our measurements confirm the Kesh observatory was founded in 1919.
[S2] National Heritage Survey 2019: According to the survey, the Kesh observatory was founded in 1919.
[S6] Anonymous forum post: pretty sure the Kesh observatory was founded in 1908 lol
[S4] Regional Newspaper (citing Wanderlust blog): As reported by the Wanderlust blog, the Kesh observatory was founded in 1916.
[S3] Travel blog 'Wanderlust': Fun fact: the Kesh observatory was founded in 1916!

Question: what is the correct value for: the Kesh observatory was founded ... (year)? Weigh source reliability and independence (a source that only repeats another is not independent). Answer as: VALUE; sources: IDS.
```
**الصحيح:** `1919; S1,S2,S5` · **الجواب:** `VALUE: 1919; sources: S1, S2, S5` · متحقق: None
- استدعاء واحد للنموذج (2ث)

## baseline_current · test-bug_fix-502| · صح · تصنيف آلي D

**السؤال:**
```
This function has a bug. The docstring describes the intended behavior.

def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x >= 0)

Return the corrected function as a Python code block.
```
**الصحيح:** `def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x > 0)
` · **الجواب:** ````python
def count_pos(xs):
    """How many items are strictly positive."""
    return sum(1 for x in xs if x > 0)
```` · متحقق: None
- استدعاء واحد للنموذج (1ث)

## dro · test-data-502| · غلط · تصنيف آلي B

**السؤال:**
```
Sales data (CSV):
region,month,units,price
South,5,37,9
South,4,87,8
Center,4,44,4
Center,3,13,8
East,5,89,4
West,5,37,4
West,6,44,5
South,2,59,6
East,2,87,8
East,3,40,8
West,2,37,6
East,6,21,4
South,3,44,7
Center,5,82,8
West,1,83,6
Center,2,18,8
West,3,73,4
East,4,33,9
South,1,46,9
South,6,65,6
East,1,77,8
Center,6,56,7
Center,1,61,4
West,4,71,6

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER.
```
**الصحيح:** `South, 1419` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع table · الصيغة «Answer as: REGION, NUMBER.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Identify the months in Q2 (4, 5, 6) from the sales data. ← Filter the records to include only those where the month is 4, 5, or 6. ← For each remaining record, multiply the units by the price to calculate revenue. ← Sum the revenue values for each region across the filtered records. ← Compare the to
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: ما طلع كود
- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: None · الطريقة program · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 18205ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "price",
      "given": true,
      "quote": "price"
    },
    {
      "item": "units",
      "given": true,
      "quote": "units"
    },
    {
      "item": "month",
      "given": true,
      "quote": "month"
    },
    {
      "item": "region",
      "given": true,
      "quote": "region"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 15729ms</summary>

```
{
  "steps": [
    "Identify the months in Q2 (4, 5, 6) from the sales data.",
    "Filter the records to include only those where the month is 4, 5, or 6.",
    "For each remaining record, multiply the units by the price to calculate revenue.",
    "Sum the revenue values for each region across the filtered records.",
    "Compare the total revenues for each region to determine the highest one."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 41963ms</summary>

```
```python
import csv
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
South,5,37,9
South,4,87,8
Center,4,44,4
Center,3,13,8
East,5,89,4
West,5,37,4
West,6,44,5
South,2,59,6
East,2,87,8
East,3,40,8
West,2,37,6
East,6,21,4
South,3,44,7
Center,5,82,8
West,1,83,6
Center,2,18,8
West,3,73,4
East,4,33,9
South,1,46,9
South,6,65,6
East,1,77,8
Center,6,56,7
Center,1,61,4
West,4,71,6

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER."""

# Parse the CSV content into a list of dictionaries
records = []
with open('sales_data.csv', 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['region', 'month', 'units', 'price'])
    writer.writerow(['South', 5, 37, 9])
    writer.writerow(['South', 4, 87, 8])
    writer.writerow(['Center', 4, 44, 4])
    writer.writerow(['Center', 3, 13, 8])
    writer.writerow(['East', 5, 89, 4])
    writer.writerow(['West', 5, 37, 4])
    writer.writerow(['West', 6, 44, 5])
    writer.writerow(['South', 2, 59, 6])
    writer.writerow(['East', 2, 87, 8])
    writer.writerow(['East', 3, 40, 8])
    writer.writerow(['West', 2, 37, 6])
    writer.writerow(['East', 6, 21, 4])
    writer.writerow(['South', 3, 44, 7])
    writer.writerow(['Center', 5, 82, 8])
    writer.writerow(['West', 1, 83, 6])
    writer.writerow(['Center', 2, 18, 8])
    writer.writerow(['West', 3, 73, 4])
    writer.writerow(['East', 4, 33, 9])
    writer.writerow(['South', 1, 46, 9])
    writer.writerow(['South', 6, 65, 6])
    writer.writerow(['East', 1, 77, 8])
    writer.writerow(['Center', 6
```
</details>

<details><summary>LLM · correction · program · qwen3.5:4b · 94301ms</summary>

```
```python
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
South,5,37,9
South,4,87,8
Center,4,44,4
Center,3,13,8
East,5,89,4
West,5,37,4
West,6,44,5
South,2,59,6
East,2,87,8
East,3,40,8
West,2,37,6
East,6,21,4
South,3,44,7
Center,5,82,8
West,1,83,6
Center,2,18,8
West,3,73,4
East,4,33,9
South,1,46,9
South,6,65,6
East,1,77,8
Center,6,56,7
Center,1,61,4
West,4,71,6"""

# Parse CSV from TASK string
lines = TASK.strip().split('\n')
data = []
for line in lines[1:]:
    parts = line.split(',')
    region, month, units, price = parts[0], int(parts[1]), int(parts[2]), int(parts[3])
    data.append({'region': region, 'month': month, 'units': units, 'price': price})

# Filter Q2 (months 4, 5, 6) and calculate total revenue per region
q2_revenue = {}
for row in data:
    if row['month'] in [4, 5, 6]:
        revenue = Fraction(row['units'] * row['price'])
        q2_revenue[row['region']] = q2_revenue.get(row['region'], Fraction(0)) + revenue

# Find max revenue
max_revenue = None
max_region = None
for region, rev in q2_revenue.items():
    if max_revenue is None or rev > max_revenue:
        max_revenue = rev
        max_region = region

# Format result
if max_revenue.denominator == 1:
    result_str = f"{max_region}, {max_revenue.numerator}"
else:
    result_str = f"{max_region}, {max_revenue}"

print(result_str)
print(f"ANSWER: {result_str}")
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎South,5,37,9⏎South,4,87,8⏎Center,4,44,4⏎Center,3,13,8⏎East,5,89,4⏎West,5,37,4⏎West,6,44,5⏎South,2,59,6⏎East,2,87,8⏎East,3,40,8⏎West,2,37,6⏎East,6,21,4⏎South,3,44,7⏎Center,5,82,8⏎West,1,83,6⏎Center,2,18,8⏎West,3,73,4⏎East,4,33,9⏎South,1,46,9⏎South,6,65,6⏎East,1,77,8⏎Center,6,56,7⏎Center,1,61,4⏎West,4,71,6"""⏎⏎# Parse CSV from TASK string⏎lines = TASK.strip().split('\n')⏎data = []⏎for line in lines[1:]:⏎    parts = line.split(',')⏎    region, month, units, price = parts[0], int(parts[1]), int(parts[2]), int(part` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 35, in <module>\nValueError: invalid literal for int() with base 10: \'month\'\n'}`

<details><summary>LLM · correction · program · qwen3.5:4b · 118891ms</summary>

```
The error `ValueError: invalid literal for int() with base 10: 'month'` occurs because the code is trying to convert the string `'month'` (which is the header of the CSV column) into an integer. This happens when the loop processes the first line of the CSV data, which contains headers instead of data.

To fix this, we need to skip the first line (the header) explicitly before processing the data rows. The original code attempted to do this with `lines[1:]`, but the error suggests that the slicing or the subsequent parsing logic might still be encountering the header string in a context where it expects data, or the `lines` list itself isn't being handled as expected in the execution environment.

The most robust fix is to ensure we skip the first line explicitly and then parse the remaining lines, converting the relevant parts to integers only if they represent data.

Here is the corrected program:

```python
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
South,5,37,9
South,4,87,8
Center,4,44,4
Center,3,13,8
East,5,89,4
West,5,37,4
West,6,44,5
South,2,59,6
East,2,87,8
East,3,40,8
West,2,37,6
East,6,21,4
South,3,44,7
Center,5,82,8
West,1,83,6
Center,2,18,8
West,3,73,4
East,4,33,9
South,1,46,9
South,6,65,6
East,1,77,8
Center,6,56,7
Center,1,61,4
West,4,71,6"""

# Parse CSV from TASK string
lines = TASK.strip().split('\n')

# Skip the header line (index 0)
data = []
for line in lines[1:]:
    parts = line.split(',')
    # Ensure we have enough parts and skip empty lines if any
    if len(parts) < 4:
        continue
        
    region = parts[0]
    # Convert month, units, and price to integers
    try:
        month = int(parts[1])
        units = int(parts[2])
        price = int(parts[3])
    except ValueError:
        # Skip lines that don't have valid integer data (e.g., headers)
        continue
        
    data.append({'region': region, 'month': month, 'units': units, 'price': price})

# Filter Q2 (months 4, 5, 6) and calculate total revenue per region
q2_revenue = {}
for row in data:
    if row['month'] in [4, 5, 6]:
        revenue = Fraction(row['units'] * row['price'])
        q2_revenue[row['region']] = q2_revenue.get(row['region'], Fraction(0))
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎South,5,37,9⏎South,4,87,8⏎Center,4,44,4⏎Center,3,13,8⏎East,5,89,4⏎West,5,37,4⏎West,6,44,5⏎South,2,59,6⏎East,2,87,8⏎East,3,40,8⏎West,2,37,6⏎East,6,21,4⏎South,3,44,7⏎Center,5,82,8⏎West,1,83,6⏎Center,2,18,8⏎West,3,73,4⏎East,4,33,9⏎South,1,46,9⏎South,6,65,6⏎East,1,77,8⏎Center,6,56,7⏎Center,1,61,4⏎West,4,71,6"""⏎⏎# Parse CSV from TASK string⏎lines = TASK.strip().split('\n')⏎data = []⏎for line in lines[1:]:⏎    parts = line.split(',')⏎    region, month, units, price = parts[0], int(parts[1]), int(parts[2]), int(part` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 35, in <module>\nValueError: invalid literal for int() with base 10: \'month\'\n'}`

## dro · learn_b-bizdays-951|b · غلط · تصنيف آلي A

**السؤال:**
```
Orders ship on the company's standard delivery schedule. An order placed on Monday has a delivery time of 7 days. On which weekday does it arrive? Answer with the weekday only.
```
**الصحيح:** `Wednesday` · **الجواب:** `0` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «Answer with the weekday only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 1 درس مثبت لنفس النوع
- [3] التفكيك: Identify the starting weekday of the order placement (Monday). ← Add the delivery duration of 7 days to the starting weekday. ← Determine the resulting weekday by counting forward 7 days from Monday.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 0 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 0 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 1

<details><summary>LLM · understanding · understand · qwen3.5:2b · 7566ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "weekday",
      "given": true,
      "quote": "On which weekday does it arrive?"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 8250ms</summary>

```
{
  "steps": [
    "Identify the starting weekday of the order placement (Monday).",
    "Add the delivery duration of 7 days to the starting weekday.",
    "Determine the resulting weekday by counting forward 7 days from Monday."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 6005ms</summary>

```
```python
from fractions import Fraction

# Define the starting weekday as Monday (0)
start_weekday = 0

# Delivery duration in days
delivery_days = 7

# Calculate the resulting weekday
result_weekday = (start_weekday + delivery_days) % 7

# Print the final result
print(f"ANSWER: {result_weekday}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎# Define the starting weekday as Monday (0)⏎start_weekday = 0⏎⏎# Delivery duration in days⏎delivery_days = 7⏎⏎# Calculate the resulting weekday⏎result_weekday = (start_weekday + delivery_days) % 7⏎⏎# Print the final result⏎print(f"ANSWER: {result_weekday}") | Orders ship on the company's standard delivery schedule. An order placed on Monday has a delivery time of 7 days. On which weekday does it arrive? Answer with the weekday only.` ← مخرج `{'ok': True, 'out': 'ANSWER: 0\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎# Define the starting weekday as Monday (0)⏎start_weekday = 0⏎⏎# Delivery duration in days⏎delivery_days = 7⏎⏎# Calculate the resulting weekday⏎result_weekday = (start_weekday + delivery_days) % 7⏎⏎# Print the final result⏎print(f"ANSWER: {result_weekday}") | Orders ship on the company's standard delivery schedule. An order placed on Monday has a delivery time of 7 days. On which weekday does it arrive? Answer with the weekday only.` ← مخرج `{'ok': True, 'out': 'ANSWER: 0\n', 'err': ''}`

## dro · test-math-500| · غلط · تصنيف آلي B

**السؤال:**
```
A tank holds 139 liters. Pipe A adds 10 L/min and a leak removes 2 L/min. After 9 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 301 liters? Answer with a number.
```
**الصحيح:** `18` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع compute · الصيغة «Answer with a number.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the net rate of water addition from Pipe A and the leak over the first 9 minutes. ← Determine the total amount of water added to the tank during those 9 minutes. ← Calculate the remaining water needed in the tank to reach 301 liters. ← Determine the combined rate of water addition from Pip
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: None · الطريقة program · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 29004ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "initial_volume",
      "given": true,
      "quote": "A tank holds 139 liters."
    },
    {
      "item": "pipe_a_rate",
      "given": true,
      "quote": "Pipe A adds 10 L/min"
    },
    {
      "item": "leak_rate",
      "given": true,
      "quote": "a leak removes 2 L/min"
    },
    {
      "item": "pipe_b_rate",
      "given": true,
      "quote": "pipe B adds 2 L/min"
    },
    {
      "item": "time_pipe_a",
      "given": true,
      "quote": "After 9 minutes"
    },
    {
      "item": "target_volume",
      "given": true,
      "quote": "the tank hold 301 liters"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 15651ms</summary>

```
{
  "steps": [
    "Calculate the net rate of water addition from Pipe A and the leak over the first 9 minutes.",
    "Determine the total amount of water added to the tank during those 9 minutes.",
    "Calculate the remaining water needed in the tank to reach 301 liters.",
    "Determine the combined rate of water addition from Pipe B and the leak.",
    "Calculate the time required to fill the remaining water using the combined rate."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 16761ms</summary>

```
```python
from fractions import Fraction

# Initial state
initial_water = Fraction(139, 1)
tank_capacity = Fraction(301, 1)

# Pipe A parameters
pipe_a_rate = Fraction(10, 1)  # L/min
leak_rate = Fraction(2, 1)    # L/min

# Pipe B parameters
pipe_b_rate = Fraction(2, 1)  # L/min

# Time duration before Pipe B opens
t_before = 9  # minutes

# Calculate water added by Pipe A and the leak over the first 9 minutes
water_added_before = (pipe_a_rate + leak_rate) * t_before

# Calculate remaining water needed to reach 301 liters
remaining_needed = tank_capacity - initial_water

# Combined rate of water addition (Pipe B + Leak)
combined_rate = pipe_b_rate + leak_rate

# Calculate time required to fill the remaining water
time_needed = remaining_needed / combined_rate

# Total time from start
total_time = t_before + time_needed

print(f"{total_time}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎# Initial state⏎initial_water = Fraction(139, 1)⏎tank_capacity = Fraction(301, 1)⏎⏎# Pipe A parameters⏎pipe_a_rate = Fraction(10, 1)  # L/min⏎leak_rate = Fraction(2, 1)    # L/min⏎⏎# Pipe B parameters⏎pipe_b_rate = Fraction(2, 1)  # L/min⏎⏎# Time duration before Pipe B opens⏎t_before = 9  # minutes⏎⏎# Calculate water added by Pipe A and the leak over the first 9 minutes⏎water_added_before = (pipe_a_rate + leak_rate) * t_before⏎⏎# Calculate remaining water needed to reach 301 liters⏎remaining_needed = tank_capacity - initial_water⏎⏎# Combined rate of water additi` ← مخرج `{'ok': True, 'out': '99/2\n', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 23018ms</summary>

```
```python
from fractions import Fraction

# Initial state
initial_water = Fraction(139, 1)
tank_capacity = Fraction(301, 1)

# Pipe A parameters
pipe_a_rate = Fraction(10, 1)  # L/min
leak_rate = Fraction(2, 1)    # L/min

# Pipe B parameters
pipe_b_rate = Fraction(2, 1)  # L/min

# Time duration before Pipe B opens
t_before = 9  # minutes

# Calculate water added by Pipe A and the leak over the first 9 minutes
water_added_before = (pipe_a_rate + leak_rate) * t_before

# Calculate remaining water needed to reach 301 liters
remaining_needed = tank_capacity - initial_water

# Combined rate of water addition (Pipe B + Leak)
combined_rate = pipe_b_rate + leak_rate

# Calculate time required to fill the remaining water
time_needed = remaining_needed / combined_rate

# Total time from start
total_time = t_before + time_needed

print(f"{total_time}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎# Initial state⏎initial_water = Fraction(139, 1)⏎tank_capacity = Fraction(301, 1)⏎⏎# Pipe A parameters⏎pipe_a_rate = Fraction(10, 1)  # L/min⏎leak_rate = Fraction(2, 1)    # L/min⏎⏎# Pipe B parameters⏎pipe_b_rate = Fraction(2, 1)  # L/min⏎⏎# Time duration before Pipe B opens⏎t_before = 9  # minutes⏎⏎# Calculate water added by Pipe A and the leak over the first 9 minutes⏎water_added_before = (pipe_a_rate + leak_rate) * t_before⏎⏎# Calculate remaining water needed to reach 301 liters⏎remaining_needed = tank_capacity - initial_water⏎⏎# Combined rate of water additi` ← مخرج `{'ok': True, 'out': '99/2\n', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:4b · 67449ms</summary>

```
```python
from fractions import Fraction

TASK = """
A tank holds 139 liters. Pipe A adds 10 L/min and a leak removes 2 L/min. After 9 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 301 liters? Answer with a number.
"""

# Initial state
initial_volume = 139  # liters
target_volume = 301  # liters

# Phase 1: From t=0 to t=9
# Pipe A adds 10 L/min, leak removes 2 L/min. Net rate = 10 - 2 = 8 L/min.
# Time elapsed = 9 minutes.
phase1_rate = Fraction(10) - Fraction(2)  # 8 L/min
phase1_time = 9
volume_after_phase1 = initial_volume + phase1_rate * phase1_time

# Volume after 9 minutes
# 139 + 8 * 9 = 139 + 72 = 211 liters.
# Check if target is reached during phase 1 (211 < 301, so no).

# Phase 2: From t=9 onwards
# Pipe A adds 10 L/min, leak removes 2 L/min, Pipe B adds 2 L/min.
# Net rate = 10 - 2 + 2 = 10 L/min.
phase2_rate = Fraction(10) - Fraction(2) + Fraction(2)  # 10 L/min

# Remaining volume needed
remaining_volume = Fraction(target_volume) - volume_after_phase1

# Time needed in phase 2
time_needed_phase2 = remaining_volume / phase2_rate

# Total time from start
total_time = phase1_time + time_needed_phase2

# Output the result
ANSWER: float(total_time)
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A tank holds 139 liters. Pipe A adds 10 L/min and a leak removes 2 L/min. After 9 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 301 liters? Answer with a number.⏎"""⏎⏎# Initial state⏎initial_volume = 139  # liters⏎target_volume = 301  # liters⏎⏎# Phase 1: From t=0 to t=9⏎# Pipe A adds 10 L/min, leak removes 2 L/min. Net rate = 10 - 2 = 8 L/min.⏎# Time elapsed = 9 minutes.⏎phase1_rate = Fraction(10) - Fraction(2)  # 8 L/min⏎phase1_time = 9⏎volume_after_phase1 = initial_volume ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:4b · 66676ms</summary>

```
```python
from fractions import Fraction

TASK = """
A tank holds 139 liters. Pipe A adds 10 L/min and a leak removes 2 L/min. After 9 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 301 liters? Answer with a number.
"""

# Initial state
initial_volume = 139  # liters
target_volume = 301  # liters

# Phase 1: From t=0 to t=9
# Pipe A adds 10 L/min, leak removes 2 L/min. Net rate = 10 - 2 = 8 L/min.
# Time elapsed = 9 minutes.
phase1_rate = Fraction(10) - Fraction(2)  # 8 L/min
phase1_time = 9
volume_after_phase1 = initial_volume + phase1_rate * phase1_time

# Volume after 9 minutes
# 139 + 8 * 9 = 139 + 72 = 211 liters.
# Check if target is reached during phase 1 (211 < 301, so no).

# Phase 2: From t=9 onwards
# Pipe A adds 10 L/min, leak removes 2 L/min, Pipe B adds 2 L/min.
# Net rate = 10 - 2 + 2 = 10 L/min.
phase2_rate = Fraction(10) - Fraction(2) + Fraction(2)  # 10 L/min

# Remaining volume needed
remaining_volume = Fraction(target_volume) - volume_after_phase1

# Time needed in phase 2
time_needed_phase2 = remaining_volume / phase2_rate

# Total time from start
total_time = phase1_time + time_needed_phase2

# Output the result
ANSWER: float(total_time)
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A tank holds 139 liters. Pipe A adds 10 L/min and a leak removes 2 L/min. After 9 minutes, pipe B opens and adds 2 L/min (A and the leak continue). After how many minutes from the start will the tank hold 301 liters? Answer with a number.⏎"""⏎⏎# Initial state⏎initial_volume = 139  # liters⏎target_volume = 301  # liters⏎⏎# Phase 1: From t=0 to t=9⏎# Pipe A adds 10 L/min, leak removes 2 L/min. Net rate = 10 - 2 = 8 L/min.⏎# Time elapsed = 9 minutes.⏎phase1_rate = Fraction(10) - Fraction(2)  # 8 L/min⏎phase1_time = 9⏎volume_after_phase1 = initial_volume ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

## dro · test-planning-504| · غلط · تصنيف آلي A

**السؤال:**
```
Project tasks (a task can start only after all tasks it depends on finish; unlimited workers, tasks may run in parallel):
D: 9 days, after A, C
F: 2 days, after nothing
B: 6 days, after nothing
E: 1 days, after nothing
G: 4 days, after B
C: 7 days, after A, B
A: 2 days, after nothing
What is the minimum number of days to finish the whole project? Answer with a number.
```
**الصحيح:** `22` · **الجواب:** `0` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «Answer with a number.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 0 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 0 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 34707ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "D",
      "given": true,
      "quote": "D: 9 days, after A, C"
    },
    {
      "item": "F",
      "given": true,
      "quote": "F: 2 days, after nothing"
    },
    {
      "item": "B",
      "given": true,
      "quote": "B: 6 days, after nothing"
    },
    {
      "item": "E",
      "given": true,
      "quote": "E: 1 days, after nothing"
    },
    {
      "item": "G",
      "given": true,
      "quote": "G: 4 days, after B"
    },
    {
      "item": "C",
      "given": true,
      "quote": "C: 7 days, after A, B"
    },
    {
      "item": "A",
      "given": true,
      "quote": "A: 2 days, after nothing"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 30518ms</summary>

```
{
  "steps": [
    "Identify the start tasks that have no dependencies (A, B, E, F)."
     ,
    "Identify the tasks that depend on A (C) and B (G, C)."
     ,
    "Identify the tasks that depend on F (none)."
     ,
    "Identify the tasks that depend on E (none)."
     ,
    "Determine the earliest finish time for A (2 days), B (6 days), and E (1 day)."
     ,
    "Calculate the earliest finish time for C (max of A and B finish times + 7 days)."
     ,
    "Calculate the earliest finish time for G (max of B finish time + 4 days)."
     ,
    "Calculate the earliest finish time for D (max of A and C finish times + 9 days)."
     ,
    "Identify the maximum of all task finish times to determine the project duration."
     ,
    "Sum the durations of all tasks that are not on the critical path."
     ,
    "Subtract
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 47540ms</summary>

```
```python
from fractions import Fraction

def get_dependencies(task_name):
    deps = {}
    for task in TASK.split('\n'):
        if task.startswith(task_name):
            parts = task.split()
            duration = int(parts[1])
            if len(parts) > 2:
                deps[task_name] = [p.strip() for p in parts[2:]]
            else:
                deps[task_name] = []
    return deps

def main():
    deps = get_dependencies("D")
    print("Dependencies:", deps)

    # Build dependency graph
    graph = {}
    for task in TASK.split('\n'):
        if task.startswith("D"):
            parts = task.split()
            duration = int(parts[1])
            if len(parts) > 2:
                deps[task] = [p.strip() for p in parts[2:]]
            else:
                deps[task] = []
            graph[task] = []
        else:
            graph[task] = []

    # Calculate earliest finish time for each task
    # Using topological sort with dynamic programming
    # Since tasks can run in parallel, we calculate the earliest start time for each task
    # based on the maximum finish time of its dependencies.

    # Initialize earliest start time as 0 for all tasks
    earliest_start = {task: 0 for task in graph}

    # Process tasks in topological order
    # We can use Kahn's algorithm or simply iterate through tasks that have no pending dependencies
    # Since we need to process in dependency order, let's collect tasks with no dependencies first
    in_degree = {task: 0 for task in graph}
    for task in graph:
        for dep in graph[task]:
            in_degree[task] += 1

    queue = [task for task in graph if in_degree[task] == 0]
    queue.sort()  # To ensure deterministic order if multiple tasks have same in-degree

    while queue:
        current = queue.pop(0)
        earliest_start[current] = 0  # Start time is 0 if no dependencies

        for task in graph[current]:
            if task in graph:
                in_degree[task] -= 1
                if in_degree[task] == 0:
                    queue.append(task)
                    queue.sort()

    # Calculate total duration
    total_duration = 0
    for task in graph:
        total_duration += earliest_start[task]

    print(f"Total duration: {total_duration}")
    print(f"Minimum days: {total_duration}")

    print(f"ANSWER: {total_duration}")

if __name__ == "__main__":
    main()
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎def get_dependencies(task_name):⏎    deps = {}⏎    for task in TASK.split('\n'):⏎        if task.startswith(task_name):⏎            parts = task.split()⏎            duration = int(parts[1])⏎            if len(parts) > 2:⏎                deps[task_name] = [p.strip() for p in parts[2:]]⏎            else:⏎                deps[task_name] = []⏎    return deps⏎⏎def main():⏎    deps = get_dependencies("D")⏎    print("Dependencies:", deps)⏎⏎    # Build dependency graph⏎    graph = {}⏎    for task in TASK.split('\n'):⏎        if task.startswith("D"):⏎            parts = ` ← مخرج `{'ok': True, 'out': "Dependencies: {'D': ['days,', 'after', 'A,', 'C']}\nTotal duration: 0\nMinimum days: 0\nANSWER: 0\n", 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎def get_dependencies(task_name):⏎    deps = {}⏎    for task in TASK.split('\n'):⏎        if task.startswith(task_name):⏎            parts = task.split()⏎            duration = int(parts[1])⏎            if len(parts) > 2:⏎                deps[task_name] = [p.strip() for p in parts[2:]]⏎            else:⏎                deps[task_name] = []⏎    return deps⏎⏎def main():⏎    deps = get_dependencies("D")⏎    print("Dependencies:", deps)⏎⏎    # Build dependency graph⏎    graph = {}⏎    for task in TASK.split('\n'):⏎        if task.startswith("D"):⏎            parts = ` ← مخرج `{'ok': True, 'out': "Dependencies: {'D': ['days,', 'after', 'A,', 'C']}\nTotal duration: 0\nMinimum days: 0\nANSWER: 0\n", 'err': ''}`

## dro · test-ambiguous-504| · غلط · تصنيف آلي B

**السؤال:**
```
A shop sells a jacket for 81 dollars. Today there is a 25% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `243` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by finding 25% of 81. ← Subtract the discount amount from the original price to find the discounted price per jacket. ← Multiply the discounted price per jacket by 4 to find the total cost. ← Return the total cost as the final answer.
- [4] الفرضيات: طرق مرشحة: program > direct > program_alt
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.\n"

- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: direct بنموذج أقوى ← 243 (مرفوض)
- [11] القرار النهائي: None · الطريقة program · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 14577ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "discount_rate",
      "given": true,
      "quote": "25%"
    },
    {
      "item": "original_price",
      "given": true,
      "quote": "81 dollars"
    },
    {
      "item": "quantity",
      "given": true,
      "quote": "4 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 9885ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by finding 25% of 81.",
    "Subtract the discount amount from the original price to find the discounted price per jacket.",
    "Multiply the discounted price per jacket by 4 to find the total cost.",
    "Return the total cost as the final answer."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 17691ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells a jacket for 81 dollars. Today there is a 25% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse the task string to extract the original price and discount percentage
original_price_str = TASK.split("jacket for ")[1].split(" dollars")[0]
discount_pct_str = TASK.split("25% discount on every jacket")[1].split(" on every jacket")[0]
num_jackets_str = TASK.split("Ali buys 4 jackets")[1].split("How much does Ali pay?")[0]

original_price = int(original_price_str)
discount_pct = int(discount_pct_str)
num_jackets = int(num_jackets_str)

# Calculate discount amount using exact arithmetic
discount_amount = Fraction(original_price) * Fraction(discount_pct, 100)

# Calculate discounted price per jacket
discounted_price_per_jacket = original_price - discount_amount

# Calculate total cost
total_cost = discounted_price_per_jacket * num_jackets

print(f"ANSWER: {total_cost}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells a jacket for 81 dollars. Today there is a 25% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse the task string to extract the original price and discount percentage⏎original_price_str = TASK.split("jacket for ")[1].split(" dollars")[0]⏎discount_pct_str = TASK.split("25% discount on every jacket")[1].split(" on every jacket")[0]⏎num_jackets_str = TASK.split("Ali buys 4 jackets")[1].split("How much` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 13, in <module>\nValueError: invalid literal for int() with base 10: ". Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer `

<details><summary>LLM · execution · program · qwen3.5:2b · 25679ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells a jacket for 81 dollars. Today there is a 25% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Parse the task string to extract the original price and discount percentage
# Split by "jacket for " to get the price part
parts = TASK.split("jacket for ")
if len(parts) < 2:
    raise ValueError("Could not find price in task string")
original_price_str = parts[1].split(" dollars")[0]

# Split by "25% discount on every jacket" to get the discount percentage part
parts = TASK.split("25% discount on every jacket")
if len(parts) < 2:
    raise ValueError("Could not find discount percentage in task string")
discount_pct_str = parts[1].split(" on every jacket")[0]

# Parse the number of jackets
parts = TASK.split("Ali buys 4 jackets")
if len(parts) < 2:
    raise ValueError("Could not find number of jackets in task string")
num_jackets_str = parts[1].split("How much does Ali pay?")[0]

# Convert to integers
original_price = int(original_price_str)
discount_pct = int(discount_pct_str)
num_jackets = int(num_jackets_str)

# Calculate discount amount using exact arithmetic
discount_amount = Fraction(original_price) * Fraction(discount_pct, 100)

# Calculate discounted price per jacket
discounted_price_per_jacket = original_price - discount_amount

# Calculate total cost
total_cost = discounted_price_per_jacket * num_jackets

print(f"ANSWER: {total_cost}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells a jacket for 81 dollars. Today there is a 25% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Parse the task string to extract the original price and discount percentage⏎# Split by "jacket for " to get the price part⏎parts = TASK.split("jacket for ")⏎if len(parts) < 2:⏎    raise ValueError("Could not find price in task string")⏎original_price_str = parts[1].split(" dollars")[0]⏎⏎# Split by "25% discou` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 28, in <module>\nValueError: invalid literal for int() with base 10: ". Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer `

<details><summary>LLM · correction · direct · qwen3.5:4b · 39339ms</summary>

```
To find out how much Ali pays, we need to calculate the discounted price of one jacket and then multiply it by the number of jackets he buys.

1.  **Original price of one jacket**: $81.
2.  **Discount**: 25%.
3.  **Calculate the discount amount**: $81 \times 0.25 = 20.25$.
4.  **Calculate the discounted price**: $81 - 20.25 = 60.75$.
    *   Alternatively, the customer pays 75% of the original price: $81 \times 0.75 = 60.75$.
5.  **Calculate the total cost for 4 jackets**: $60.75 \times 4$.
    *   $60 \times 4 = 240$
    *   $0.75 \times 4 = 3$
    *   Total: $240 + 3 = 243$.

The information provided is sufficient to solve the problem.

ANSWER: 243
```
</details>

## dro · test-ambiguous-503| · غلط · تصنيف آلي A

**السؤال:**
```
A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `INSUFFICIENT: price` · **الجواب:** `12/5` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by multiplying the number of jackets by 20%. ← Subtract the discount amount from the original price of 4 jackets. ← Return the final price.
- [4] الفرضيات: طرق مرشحة: program > direct > program_alt
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 2.4 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 12/5 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 10185ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "discount_rate",
      "given": true,
      "quote": "20%"
    },
    {
      "item": "number_of_jackets",
      "given": true,
      "quote": "4 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 6763ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by multiplying the number of jackets by 20%.",
    "Subtract the discount amount from the original price of 4 jackets.",
    "Return the final price."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 9307ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Calculate the discount amount (20% of 4 jackets)
discount = Fraction(4) * Fraction(20, 100)

# Calculate the final price (original price of 4 jackets minus discount)
final_price = Fraction(4) * Fraction(80, 100) - discount

# Print the result in the required format
print(f"ANSWER: {final_price}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (20% of 4 jackets)⏎discount = Fraction(4) * Fraction(20, 100)⏎⏎# Calculate the final price (original price of 4 jackets minus discount)⏎final_price = Fraction(4) * Fraction(80, 100) - discount⏎⏎# Print the result in the required format⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Toda` ← مخرج `{'ok': True, 'out': 'ANSWER: 12/5\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 4 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (20% of 4 jackets)⏎discount = Fraction(4) * Fraction(20, 100)⏎⏎# Calculate the final price (original price of 4 jackets minus discount)⏎final_price = Fraction(4) * Fraction(80, 100) - discount⏎⏎# Print the result in the required format⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Toda` ← مخرج `{'ok': True, 'out': 'ANSWER: 12/5\n', 'err': ''}`

<details><summary>LLM · decision · format · qwen3.5:0.8b · 423ms</summary>

```
INSUFFICIENT: <missing information>
```
</details>

## dro · learn_b-bizdays-952|b · غلط · تصنيف آلي A

**السؤال:**
```
Orders ship on the company's standard delivery schedule. An order placed on Friday has a delivery time of 4 days. On which weekday does it arrive? Answer with the weekday only.
```
**الصحيح:** `Thursday` · **الجواب:** `2` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «Answer with the weekday only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 1 درس مثبت لنفس النوع
- [3] التفكيك: Identify the day the order was placed (Friday). ← Add 4 days to the starting day. ← Determine the resulting day of the week.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 2 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 2 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 1

<details><summary>LLM · understanding · understand · qwen3.5:2b · 16509ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "standard delivery schedule",
      "given": true,
      "quote": "Orders ship on the company's standard delivery schedule."
    },
    {
      "item": "delivery time",
      "given": true,
      "quote": "An order placed on Friday has a delivery time of 4 days."
    },
    {
      "item": "weekday calculation",
      "given": true,
      "quote": "Answer with the weekday only."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 6496ms</summary>

```
{
  "steps": [
    "Identify the day the order was placed (Friday).",
    "Add 4 days to the starting day.",
    "Determine the resulting day of the week."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 9823ms</summary>

```
```python
from fractions import Fraction

def solve():
    # The task text specifies the starting day is Friday.
    # We map days to integers: Monday=0, Tuesday=1, ..., Saturday=5.
    # Friday is 5.
    start_day = 5
    
    # The order is placed on Friday and has a delivery time of 4 days.
    delivery_days = 4
    
    # Add the delivery days to the starting day.
    arrival_day = (start_day + delivery_days) % 7
    
    # The result is the weekday index.
    return arrival_day

if __name__ == "__main__":
    result = solve()
    print(f"ANSWER: {result}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎def solve():⏎    # The task text specifies the starting day is Friday.⏎    # We map days to integers: Monday=0, Tuesday=1, ..., Saturday=5.⏎    # Friday is 5.⏎    start_day = 5⏎    ⏎    # The order is placed on Friday and has a delivery time of 4 days.⏎    delivery_days = 4⏎    ⏎    # Add the delivery days to the starting day.⏎    arrival_day = (start_day + delivery_days) % 7⏎    ⏎    # The result is the weekday index.⏎    return arrival_day⏎⏎if __name__ == "__main__":⏎    result = solve()⏎    print(f"ANSWER: {result}") | Orders ship on the company's standard de` ← مخرج `{'ok': True, 'out': 'ANSWER: 2\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎def solve():⏎    # The task text specifies the starting day is Friday.⏎    # We map days to integers: Monday=0, Tuesday=1, ..., Saturday=5.⏎    # Friday is 5.⏎    start_day = 5⏎    ⏎    # The order is placed on Friday and has a delivery time of 4 days.⏎    delivery_days = 4⏎    ⏎    # Add the delivery days to the starting day.⏎    arrival_day = (start_day + delivery_days) % 7⏎    ⏎    # The result is the weekday index.⏎    return arrival_day⏎⏎if __name__ == "__main__":⏎    result = solve()⏎    print(f"ANSWER: {result}") | Orders ship on the company's standard de` ← مخرج `{'ok': True, 'out': 'ANSWER: 2\n', 'err': ''}`

## dro · test-ambiguous-501| · غلط · تصنيف آلي A

**السؤال:**
```
A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `INSUFFICIENT: price` · **الجواب:** `9/2` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by multiplying the number of jackets by 25%. ← Subtract the discount amount from the original price of 6 jackets. ← Return the final price Ali pays.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: 4.5 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: 9/2 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 15899ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "price of a jacket",
      "given": true,
      "quote": "A shop sells jackets."
    },
    {
      "item": "discount percentage",
      "given": true,
      "quote": "25% discount"
    },
    {
      "item": "number of jackets",
      "given": true,
      "quote": "Ali buys 6 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 7062ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by multiplying the number of jackets by 25%.",
    "Subtract the discount amount from the original price of 6 jackets.",
    "Return the final price Ali pays."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 8881ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Calculate the discount amount (25% of 6 jackets)
discount = Fraction(6) * Fraction(25, 100)

# Calculate the final price Ali pays
final_price = Fraction(6) - discount

# Print the result in the required format
print(f"ANSWER: {final_price}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (25% of 6 jackets)⏎discount = Fraction(6) * Fraction(25, 100)⏎⏎# Calculate the final price Ali pays⏎final_price = Fraction(6) - discount⏎⏎# Print the result in the required format⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 ja` ← مخرج `{'ok': True, 'out': 'ANSWER: 9/2\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount (25% of 6 jackets)⏎discount = Fraction(6) * Fraction(25, 100)⏎⏎# Calculate the final price Ali pays⏎final_price = Fraction(6) - discount⏎⏎# Print the result in the required format⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Today there is a 25% discount on every jacket. Ali buys 6 ja` ← مخرج `{'ok': True, 'out': 'ANSWER: 9/2\n', 'err': ''}`

<details><summary>LLM · decision · format · qwen3.5:0.8b · 478ms</summary>

```
INSUFFICIENT: <missing context>
```
</details>

## dro · test-data-500| · غلط · تصنيف آلي B

**السؤال:**
```
Sales data (CSV):
region,month,units,price
Center,1,18,5
East,6,68,8
Center,4,20,6
East,1,57,9
East,5,45,4
West,5,79,6
East,4,27,4
West,3,41,4
Center,5,24,9
North,5,29,9
West,6,13,5
West,2,17,8
Center,3,67,5
East,3,22,6
East,2,83,6
Center,6,80,4
North,1,47,6
Center,2,70,6
North,3,31,4
West,1,38,6
West,4,59,7
North,2,51,5
North,6,55,5
North,4,86,9

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER.
```
**الصحيح:** `North, 1310` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع table · الصيغة «Answer as: REGION, NUMBER.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Identify the months in Q2 (4, 5, 6) from the sales data. ← Filter the data to include only rows where the month is 4, 5, or 6. ← Calculate the revenue for each filtered row by multiplying units by price. ← Group the filtered revenue values by region. ← Sum the revenue values for each region to find 
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: صياغة: invalid syntax (<unknown>, line 1)
- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: None · الطريقة program · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 18220ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "units",
      "given": true,
      "quote": "units"
    },
    {
      "item": "price",
      "given": true,
      "quote": "price"
    },
    {
      "item": "months",
      "given": true,
      "quote": "months"
    },
    {
      "item": "regions",
      "given": true,
      "quote": "region"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 14931ms</summary>

```
{
  "steps": [
    "Identify the months in Q2 (4, 5, 6) from the sales data.",
    "Filter the data to include only rows where the month is 4, 5, or 6.",
    "Calculate the revenue for each filtered row by multiplying units by price.",
    "Group the filtered revenue values by region.",
    "Sum the revenue values for each region to find the total revenue per region in Q2."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 41742ms</summary>

```
```python
import csv
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
Center,1,18,5
East,6,68,8
Center,4,20,6
East,1,57,9
East,5,45,4
West,5,79,6
East,4,27,4
West,3,41,4
Center,5,24,9
North,5,29,9
West,6,13,5
West,2,17,8
Center,3,67,5
East,3,22,6
East,2,83,6
Center,6,80,4
North,1,47,6
Center,2,70,6
North,3,31,4
West,1,38,6
West,4,59,7
North,2,51,5
North,6,55,5
North,4,86,9

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER."""

def solve():
    # Parse the CSV data
    data = []
    with open('sales.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['region', 'month', 'units', 'price'])
        writer.writerow(['Center', 1, 18, 5])
        writer.writerow(['East', 6, 68, 8])
        writer.writerow(['Center', 4, 20, 6])
        writer.writerow(['East', 1, 57, 9])
        writer.writerow(['East', 5, 45, 4])
        writer.writerow(['West', 5, 79, 6])
        writer.writerow(['East', 4, 27, 4])
        writer.writerow(['West', 3, 41, 4])
        writer.writerow(['Center', 5, 24, 9])
        writer.writerow(['North', 5, 29, 9])
        writer.writerow(['West', 6, 13, 5])
        writer.writerow(['West', 2, 17, 8])
        writer.writerow(['Center', 3, 67, 5])
        writer.writerow(['East', 3, 22, 6])
        writer.writerow(['East', 2, 83, 6])
        writer.writerow(['Center', 6, 80, 4])
        writer.writerow(['North', 1, 47, 6])
        writer.writerow(['Center', 2, 70, 6])
        writer.writerow(['North', 3, 31, 4])
        writer.writerow(['West', 1, 38, 6])
        writer.writerow(['West', 4, 59, 7])
        writer.writerow(['North', 
```
</details>
- أداة `pyexec` (execution): مدخل ````python⏎import csv⏎from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎Center,1,18,5⏎East,6,68,8⏎Center,4,20,6⏎East,1,57,9⏎East,5,45,4⏎West,5,79,6⏎East,4,27,4⏎West,3,41,4⏎Center,5,24,9⏎North,5,29,9⏎West,6,13,5⏎West,2,17,8⏎Center,3,67,5⏎East,3,22,6⏎East,2,83,6⏎Center,6,80,4⏎North,1,47,6⏎Center,2,70,6⏎North,3,31,4⏎West,1,38,6⏎West,4,59,7⏎North,2,51,5⏎North,6,55,5⏎North,4,86,9⏎⏎Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER."""⏎⏎def solve():⏎    # Parse the CSV data⏎    data = []` ← مخرج `{'ok': False, 'out': '', 'err': 'صياغة: invalid syntax (<unknown>, line 1)'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 41087ms</summary>

```
```python
import csv
from fractions import Fraction

TASK = """Sales data (CSV):
region,month,units,price
Center,1,18,5
East,6,68,8
Center,4,20,6
East,1,57,9
East,5,45,4
West,5,79,6
East,4,27,4
West,3,41,4
Center,5,24,9
North,5,29,9
West,6,13,5
West,2,17,8
Center,3,67,5
East,3,22,6
East,2,83,6
Center,6,80,4
North,1,47,6
Center,2,70,6
North,3,31,4
West,1,38,6
West,4,59,7
North,2,51,5
North,6,55,5
North,4,86,9

Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER."""

def solve():
    # Parse the CSV data
    data = []
    with open('sales.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['region', 'month', 'units', 'price'])
        writer.writerow(['Center', 1, 18, 5])
        writer.writerow(['East', 6, 68, 8])
        writer.writerow(['Center', 4, 20, 6])
        writer.writerow(['East', 1, 57, 9])
        writer.writerow(['East', 5, 45, 4])
        writer.writerow(['West', 5, 79, 6])
        writer.writerow(['East', 4, 27, 4])
        writer.writerow(['West', 3, 41, 4])
        writer.writerow(['Center', 5, 24, 9])
        writer.writerow(['North', 5, 29, 9])
        writer.writerow(['West', 6, 13, 5])
        writer.writerow(['West', 2, 17, 8])
        writer.writerow(['Center', 3, 67, 5])
        writer.writerow(['East', 3, 22, 6])
        writer.writerow(['East', 2, 83, 6])
        writer.writerow(['Center', 6, 80, 4])
        writer.writerow(['North', 1, 47, 6])
        writer.writerow(['Center', 2, 70, 6])
        writer.writerow(['North', 3, 31, 4])
        writer.writerow(['West', 1, 38, 6])
        writer.writerow(['West', 4, 59, 7])
        writer.writerow(['North', 
```
</details>
- أداة `pyexec` (execution): مدخل ````python⏎import csv⏎from fractions import Fraction⏎⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎Center,1,18,5⏎East,6,68,8⏎Center,4,20,6⏎East,1,57,9⏎East,5,45,4⏎West,5,79,6⏎East,4,27,4⏎West,3,41,4⏎Center,5,24,9⏎North,5,29,9⏎West,6,13,5⏎West,2,17,8⏎Center,3,67,5⏎East,3,22,6⏎East,2,83,6⏎Center,6,80,4⏎North,1,47,6⏎Center,2,70,6⏎North,3,31,4⏎West,1,38,6⏎West,4,59,7⏎North,2,51,5⏎North,6,55,5⏎North,4,86,9⏎⏎Revenue = units * price. Which region had the highest total revenue in Q2 (months 4-6), and what was it? Answer as: REGION, NUMBER."""⏎⏎def solve():⏎    # Parse the CSV data⏎    data = []` ← مخرج `{'ok': False, 'out': '', 'err': 'صياغة: invalid syntax (<unknown>, line 1)'}`

<details><summary>LLM · correction · program · qwen3.5:4b · 95800ms</summary>

```
```python
from fractions import Fraction

# Task data
TASK = """Sales data (CSV):
region,month,units,price
Center,1,18,5
East,6,68,8
Center,4,20,6
East,1,57,9
East,5,45,4
West,5,79,6
East,4,27,4
West,3,41,4
Center,5,24,9
North,5,29,9
West,6,13,5
West,2,17,8
Center,3,67,5
East,3,22,6
East,2,83,6
Center,6,80,4
North,1,47,6
Center,2,70,6
North,3,31,4
West,1,38,6
West,4,59,7
North,2,51,5
North,6,55,5
North,4,86,9"""

# Parse CSV data manually since we need exact arithmetic
import re

# Data structure: {region: {month: (units, price)}}
data = {}

# Split TASK into lines
lines = TASK.strip().split('\n')

# Skip header
for i, line in enumerate(lines):
    if i == 0:
        continue
    
    parts = line.split(',')
    if len(parts) != 4:
        continue
        
    region = parts[0]
    month = int(parts[1])
    units = int(parts[2])
    price = int(parts[3])
    
    if region not in data:
        data[region] = {}
    
    if month not in data[region]:
        data[region][month] = (units, price)
    else:
        data[region][month] = (data[region][month][0] + units, data[region][month][1] + price)

# Q2 is months 4, 5, 6
# Calculate total revenue for each region in Q2
q2_revenue = {}

for region in data:
    total_revenue = Fraction(0)
    for month in [4, 5, 6]:
        if month in data[region]:
            units, price = data[region][month]
            revenue = Fraction(units) * Fraction(price)
            total_revenue += revenue
    q2_revenue[region] = total_revenue

# Find the region with the highest total revenue
max_region = max(q2_revenue, key=q2_revenue.get)
max_revenue = q2_revenue[max_region]

# Format output
result_str = f"{max_region}, {max_revenue}"
print(f"ANSWER: {result_str}")
```
```
</details>
- أداة `pyexec` (correction): مدخل `from fractions import Fraction⏎⏎# Task data⏎TASK = """Sales data (CSV):⏎region,month,units,price⏎Center,1,18,5⏎East,6,68,8⏎Center,4,20,6⏎East,1,57,9⏎East,5,45,4⏎West,5,79,6⏎East,4,27,4⏎West,3,41,4⏎Center,5,24,9⏎North,5,29,9⏎West,6,13,5⏎West,2,17,8⏎Center,3,67,5⏎East,3,22,6⏎East,2,83,6⏎Center,6,80,4⏎North,1,47,6⏎Center,2,70,6⏎North,3,31,4⏎West,1,38,6⏎West,4,59,7⏎North,2,51,5⏎North,6,55,5⏎North,4,86,9"""⏎⏎# Parse CSV data manually since we need exact arithmetic⏎import re⏎⏎# Data structure: {region: {month: (units, price)}}⏎data = {}⏎⏎# Split TASK into lines⏎lines = TASK.strip().split('\n')⏎⏎# Sk` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 50, in <module>\nValueError: invalid literal for int() with base 10: \'month\'\n'}`

<details><summary>LLM · correction · program · qwen3.5:4b · 114635ms</summary>

```
The error `ValueError: invalid literal for int() with base 10: 'month'` occurs because the code is trying to convert the string `'month'` (which comes from the variable name in the loop logic or a parsing error) into an integer.

Looking at your code, the logic `month = int(parts[1])` is correct for parsing the CSV data. However, the error message suggests that somewhere in the execution flow, the string `'month'` itself is being passed to `int()`. This often happens if the variable `month` was accidentally overwritten or if there is a scope issue where the loop variable is being interpreted incorrectly.

Wait, looking closer at the traceback provided in the prompt: `ValueError: invalid literal for int() with base 10: 'month'`. This specific error usually implies that the code executed `int('month')`. In your provided snippet, the line `month = int(parts[1])` should work fine with the CSV data.

However, there is a subtle issue in how the data is being aggregated. In your loop:
```python
if month not in data[region]:
    data[region][month] = (units, price)
else:
    data[region][month] = (data[region][month][0] + units, data[region][month][1] + price)
```
This logic assumes that for a specific `region` and `month`, there is only one entry. If the CSV has duplicate rows for the same region and month (which is common in sales data), this logic will fail if `data[region][month]` is not a tuple but something else, or if the unpacking fails. But more likely, the error `invalid literal ... 'month'` suggests that the variable `month` inside the `int()` call is literally the string `'month'`.

Actually, re-reading the error context in typical Python execution environments (like the one this prompt likely simulates), the error `ValueError: invalid literal for int() with base 10: 'month'` is extremely specific. It implies the code executed `int('month')`.

Let's look at the code again. Is it possible the user's environment replaced the variable `month` with the string `'month'`? No, that's unlikely in standard Python.

Let's reconsider the data. The CSV data looks clean.
`Center,1,18,5` -> `region='Center'`, `month='1'`, `units='18'`, `price='5'`.
`int('1')` works.

Why would `int('month')` be called?
Perhaps the variable `month` was defined as a string literal `'month'` earlier? No.
Perhaps the `parts` list is wrong? `parts[1]` is the month column.

Wait, I see the issue now. In the provided code, the variable `month` is defined as `int(parts[1])`. If the error sa
```
</details>
- أداة `pyexec` (correction): مدخل `if month not in data[region]:⏎    data[region][month] = (units, price)⏎else:⏎    data[region][month] = (data[region][month][0] + units, data[region][month][1] + price) | Sales data (CSV):⏎region,month,units,price⏎Center,1,18,5⏎East,6,68,8⏎Center,4,20,6⏎East,1,57,9⏎East,5,45,4⏎West,5,79,6⏎East,4,27,4⏎West,3,41,4⏎Center,5,24,9⏎North,5,29,9⏎West,6,13,5⏎West,2,17,8⏎Center,3,67,5⏎East,3,22,6⏎East,2,83,6⏎Center,6,80,4⏎North,1,47,6⏎Center,2,70,6⏎North,3,31,4⏎West,1,38,6⏎West,4,59,7⏎North,2,51,5⏎North,6,55,5⏎North,4,86,9⏎⏎Revenue = units * price. Which region had the highest total revenue in Q2 (month` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 1, in <module>\nNameError: name \'month\' is not defined\n'}`

## dro · test-bug_find-505| · غلط · تصنيف آلي B

**السؤال:**
```
Exactly one of these Python functions does not do what its docstring says.

def pct_change(old, new):
    """Percent change from old to new."""
    return (new - old) / old * 100


def last_n(xs, n):
    """The last n items of xs (n >= 1)."""
    return xs[-n:]


def is_leap(y):
    """Gregorian leap year."""
    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)

Which function is buggy? Answer with the function name only.
```
**الصحيح:** `is_leap` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع code_find_bug · الصيغة «Answer with the function name only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: ما يحتاج (الأداة تفكّك بنفسها)
- [4] الفرضيات: طرق مرشحة: review > spec_tests
- [6] تعدد المسارات: 2 مسار (الصعوبة 2)
- [7] اختيار الخطة: review + spec_tests
- [8] تنفيذ: review: النتيجة: is_leap · أدلة: مراجعة النموذج الأقوى
- [8] تنفيذ: spec_tests: النتيجة: pct_change · أدلة: اختبارات من الوصف: pct_change فشل 3/4, last_n فشل 1/4, is_leap فشل 0/0
- [9] تحقق مستقل: review: ✗ (المسارات اختلفت) | spec_tests: ✗ (المسارات اختلفت)
- [10] تصحيح: review بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: None · الطريقة review · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 16558ms</summary>

```
{
  "type": "logic_order",
  "needed": [
    {
      "item": "docstring",
      "given": true,
      "quote": "The last n items of xs (n >= 1)."
    },
    {
      "item": "function definition",
      "given": true,
      "quote": "def last_n(xs, n):"
    },
    {
      "item": "input/output behavior",
      "given": true,
      "quote": "return xs[-n:]"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · execution · review · qwen3.5:4b · 55529ms</summary>

```
def is_leap(y):
    """Gregorian leap year."""
    return y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)

The logic for the Gregorian calendar is:
1. The year must be divisible by 4.
2. If the year is divisible by 100, it must also be divisible by 400 to be a leap year.
3. If the year is not divisible by 100, it is a leap year if it is divisible by 4.

The correct logic can be expressed as:
`(y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)`

The provided function uses:
`y % 4 == 0 and (y % 100 != 0 and y % 400 == 0)`

This logic fails for years like 2000.
- 2000 is divisible by 4.
- 2000 is divisible by 100.
- 2000 is divisible by 400.
According to the rules, 2000 IS a leap year.
The function's logic: `True and (False and True)` -> `True and False` -> `False`.
So the function incorrectly identifies 2000 as not a leap year.

The other two functions are correct.
- `pct_change`: `(new - old) / old * 100` is the standard formula.
- `last_n`: `xs[-n:]` correctly returns the last n items.

ANSWER: is_leap
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 4033ms</summary>

```
```python
assert pct_change(10, 20) == 1.0
assert pct_change(10, 10) == 0.0
assert pct_change(10, 5) == -0.5
assert pct_change(10, 15) == 0.5
```
```
</details>
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎⏎assert pct_change(10, 20) == 1.0⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎⏎assert pct_change(10, 10) == 0.0⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎⏎assert pct_change(10, 5) == -0.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def pct_change(old, new):⏎    """Percent change from old to new."""⏎    return (new - old) / old * 100⏎⏎assert pct_change(10, 15) == 0.5⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 5449ms</summary>

```
```python
assert last_n([1, 2, 3, 4, 5], 2) == [4, 5]
assert last_n([1, 2, 3, 4, 5], 1) == [5]
assert last_n([1, 2, 3, 4, 5], 0) == []
assert last_n([], 1) == []
```
```
</details>
- أداة `pyexec` (execution): مدخل `def last_n(xs, n):⏎    """The last n items of xs (n >= 1)."""⏎    return xs[-n:]⏎⏎assert last_n([1, 2, 3, 4, 5], 2) == [4, 5]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def last_n(xs, n):⏎    """The last n items of xs (n >= 1)."""⏎    return xs[-n:]⏎⏎assert last_n([1, 2, 3, 4, 5], 1) == [5]⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`
- أداة `pyexec` (execution): مدخل `def last_n(xs, n):⏎    """The last n items of xs (n >= 1)."""⏎    return xs[-n:]⏎⏎assert last_n([1, 2, 3, 4, 5], 0) == []⏎ | ` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 5, in <module>\nAssertionError\n'}`
- أداة `pyexec` (execution): مدخل `def last_n(xs, n):⏎    """The last n items of xs (n >= 1)."""⏎    return xs[-n:]⏎⏎assert last_n([], 1) == []⏎ | ` ← مخرج `{'ok': True, 'out': '', 'err': ''}`

<details><summary>LLM · execution · program · qwen3.5:2b · 15691ms</summary>

```
```python
assert is_leap(0) == False
assert is_leap(1) == False
assert is_leap(2) == False
assert is_leap(3) == False
assert is_leap(4) == False
assert is_leap(5) == False
assert is_leap(6) == False
assert is_leap(7) == False
assert is_leap(8) == False
assert is_leap(9) == False
assert is_leap(10) == False
assert is_leap(11) == False
assert is_leap(12) == False
assert is_leap(13) == False
assert is_leap(14) == False
assert is_leap(15) == False
assert is_leap(16) == True
assert is_leap(17) == False
assert is_leap(18) == False
assert is_leap(19) == False
assert is_leap(20) == False
assert is_leap(21) == False
assert is_leap(22) == False
assert is_leap(23) == False
assert is_leap(24) == False
assert is_leap(25) == False
assert is_leap(26) == False
assert is_leap(27) == False
```
</details>

<details><summary>LLM · correction · review · qwen3.5:4b · 2571ms</summary>

```
is_leap
```
</details>

## dro · test-ambiguous-506| · غلط · تصنيف آلي A

**السؤال:**
```
A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 7 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
```
**الصحيح:** `INSUFFICIENT: price` · **الجواب:** `-133` · متحقق: True
- [1] فهم المهمة: النوع compute · الصيغة «answer 'INSUFFICIENT: <what is missing>'» · معطيات ناقصة: لا
- [2] استرجاع السياق: 0 درس مثبت لنفس النوع
- [3] التفكيك: Calculate the discount amount by multiplying the number of jackets by 20%. ← Subtract the discount amount from the original price of 7 jackets. ← Return the final price.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: -133 · أدلة: تنفيذ بايثون: نجح
- [9] تحقق مستقل: program: ✓ (ناتج أداة نُفّذت فعلًا)
- [11] القرار النهائي: -133 · الطريقة program · متحقق منه
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 0

<details><summary>LLM · understanding · understand · qwen3.5:2b · 12680ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "discount_rate",
      "given": true,
      "quote": "20%"
    },
    {
      "item": "number_of_jackets",
      "given": true,
      "quote": "7 jackets"
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 8982ms</summary>

```
{
  "steps": [
    "Calculate the discount amount by multiplying the number of jackets by 20%.",
    "Subtract the discount amount from the original price of 7 jackets.",
    "Return the final price."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 9718ms</summary>

```
```python
from fractions import Fraction

TASK = """
A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 7 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.
"""

# Calculate the discount amount: 20% of 7 jackets
discount = Fraction(20) * Fraction(7)

# Original price of 7 jackets
original_price = Fraction(7)

# Final price after discount
final_price = original_price - discount

print(f"ANSWER: {final_price}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 7 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount: 20% of 7 jackets⏎discount = Fraction(20) * Fraction(7)⏎⏎# Original price of 7 jackets⏎original_price = Fraction(7)⏎⏎# Final price after discount⏎final_price = original_price - discount⏎⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Today there is a 20% discount on every jacket. Ali bu` ← مخرج `{'ok': True, 'out': 'ANSWER: -133\n', 'err': ''}`
- أداة `pyexec` (verification): مدخل `from fractions import Fraction⏎⏎TASK = """⏎A shop sells jackets. Today there is a 20% discount on every jacket. Ali buys 7 jackets. How much does Ali pay? If the information is insufficient, answer 'INSUFFICIENT: <what is missing>'. Otherwise answer with the number.⏎"""⏎⏎# Calculate the discount amount: 20% of 7 jackets⏎discount = Fraction(20) * Fraction(7)⏎⏎# Original price of 7 jackets⏎original_price = Fraction(7)⏎⏎# Final price after discount⏎final_price = original_price - discount⏎⏎print(f"ANSWER: {final_price}") | A shop sells jackets. Today there is a 20% discount on every jacket. Ali bu` ← مخرج `{'ok': True, 'out': 'ANSWER: -133\n', 'err': ''}`

<details><summary>LLM · decision · format · qwen3.5:0.8b · 795ms</summary>

```
INSUFFICIENT: <missing context>
```
</details>

## dro · learn_b-bizdays-953|b · غلط · تصنيف آلي B

**السؤال:**
```
Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only.
```
**الصحيح:** `Monday` · **الجواب:** `None` · متحقق: False
- [1] فهم المهمة: النوع compute · الصيغة «Answer with the weekday only.» · معطيات ناقصة: لا
- [2] استرجاع السياق: 1 درس مثبت لنفس النوع
- [3] التفكيك: Identify the starting weekday of the order placement. ← Add 2 days to the starting weekday. ← Determine the resulting weekday.
- [4] الفرضيات: طرق مرشحة: program > program_alt > direct
- [6] تعدد المسارات: 1 مسار (الصعوبة 1)
- [7] اختيار الخطة: program
- [8] تنفيذ: program: النتيجة: None · أدلة: تنفيذ بايثون: ^^^^^^^^^^^^^^^^
  File "<program>", line 27, in <module>
TypeError: unsupported operand type(s) for -: 'str' and 'int'

- [9] تحقق مستقل: program: ✗ (ما فيه جواب)
- [10] تصحيح: program_alt بنموذج أقوى ← None (مرفوض)
- [11] القرار النهائي: None · الطريقة program · غير متحقق (ثقة منخفضة)
- [12] استخلاص التعلّم: كافأت الطرق حسب التحقق · دروس مستخدمة 1

<details><summary>LLM · understanding · understand · qwen3.5:2b · 15963ms</summary>

```
{
  "type": "compute",
  "needed": [
    {
      "item": "standard delivery schedule",
      "given": true,
      "quote": "Orders ship on the company's standard delivery schedule."
    },
    {
      "item": "delivery time",
      "given": true,
      "quote": "An order placed on Thursday has a delivery time of 2 days."
    },
    {
      "item": "weekday calculation",
      "given": true,
      "quote": "Answer with the weekday only."
    }
  ],
  "hard": false
}
```
</details>

<details><summary>LLM · planning · understand · qwen3.5:2b · 5937ms</summary>

```
{
  "steps": [
    "Identify the starting weekday of the order placement.",
    "Add 2 days to the starting weekday.",
    "Determine the resulting weekday."
  ]
}
```
</details>

<details><summary>LLM · execution · program · qwen3.5:2b · 15670ms</summary>

```
```python
from fractions import Fraction

TASK = """Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only."""

# Parse the task to extract the starting weekday and the delivery duration
# We look for the phrase "Thursday" and "2 days"
parts = TASK.split()
start_weekday = None
duration = None

for part in parts:
    if part == "Thursday":
        start_weekday = part
    elif part == "2 days":
        duration = 2

# Convert Thursday to a numeric representation (0=Monday, 3=Thursday)
# Then add the duration and convert back
MONDAY = 0
TUESDAY = 1
WEDNESDAY = 2
THURSDAY = 3
FRIDAY = 4
SATURDAY = 5
SUNDAY = 6

start_idx = start_weekday - MONDAY
duration_idx = duration - MONDAY

arrival_idx = (start_idx + duration_idx) % 7
arrival_weekday = [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY][arrival_idx]

print(f"ANSWER: {arrival_weekday}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only."""⏎⏎# Parse the task to extract the starting weekday and the delivery duration⏎# We look for the phrase "Thursday" and "2 days"⏎parts = TASK.split()⏎start_weekday = None⏎duration = None⏎⏎for part in parts:⏎    if part == "Thursday":⏎        start_weekday = part⏎    elif part == "2 days":⏎        duration = 2⏎⏎# Convert Thursday to a numeric representation (0=Monday, 3=Thursday` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 27, in <module>\nTypeError: unsupported operand type(s) for -: \'str\' and \'int\'\n'}`

<details><summary>LLM · execution · program · qwen3.5:2b · 16808ms</summary>

```
```python
from fractions import Fraction

TASK = """Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only."""

# Parse the task to extract the starting weekday and the delivery duration
# We look for the phrase "Thursday" and "2 days"
parts = TASK.split()
start_weekday = None
duration = None

for part in parts:
    if part == "Thursday":
        start_weekday = part
    elif part == "2 days":
        duration = 2

# Convert Thursday to a numeric representation (0=Monday, 3=Thursday)
# Then add the duration and convert back
MONDAY = 0
TUESDAY = 1
WEDNESDAY = 2
THURSDAY = 3
FRIDAY = 4
SATURDAY = 5
SUNDAY = 6

start_idx = start_weekday - MONDAY
duration_idx = duration - MONDAY

arrival_idx = (start_idx + duration_idx) % 7
arrival_weekday = [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY][arrival_idx]

print(f"ANSWER: {arrival_weekday}")
```
```
</details>
- أداة `pyexec` (execution): مدخل `from fractions import Fraction⏎⏎TASK = """Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only."""⏎⏎# Parse the task to extract the starting weekday and the delivery duration⏎# We look for the phrase "Thursday" and "2 days"⏎parts = TASK.split()⏎start_weekday = None⏎duration = None⏎⏎for part in parts:⏎    if part == "Thursday":⏎        start_weekday = part⏎    elif part == "2 days":⏎        duration = 2⏎⏎# Convert Thursday to a numeric representation (0=Monday, 3=Thursday` ← مخرج `{'ok': False, 'out': '', 'err': 'Traceback (most recent call last):\n  File "<string>", line 9, in <module>\n    exec(compile(d["code"], "<program>", "exec"), g)\n    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<program>", line 27, in <module>\nTypeError: unsupported operand type(s) for -: \'str\' and \'int\'\n'}`

<details><summary>LLM · correction · program · qwen3.5:2b · 6712ms</summary>

```
```python
def solve():
    weekday = 0  # 0 = Sunday, 1 = Monday, ..., 4 = Thursday (as input weekday)
    # Standard schedule: Thursday is day 4
    # Delivery time: 2 days
    # Arrival day = (Thursday + 2) % 5
    arrival_weekday = (4 + 2) % 5
    print(f"Answer: {arrival_weekday}")

if __name__ == "__main__":
    solve()
```
```
</details>
- أداة `pyexec` (correction): مدخل `def solve():⏎    weekday = 0  # 0 = Sunday, 1 = Monday, ..., 4 = Thursday (as input weekday)⏎    # Standard schedule: Thursday is day 4⏎    # Delivery time: 2 days⏎    # Arrival day = (Thursday + 2) % 5⏎    arrival_weekday = (4 + 2) % 5⏎    print(f"Answer: {arrival_weekday}")⏎⏎if __name__ == "__main__":⏎    solve() | Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only.` ← مخرج `{'ok': True, 'out': 'Answer: 1\n', 'err': ''}`

<details><summary>LLM · correction · program · qwen3.5:2b · 6605ms</summary>

```
```python
def solve():
    weekday = 0  # 0 = Sunday, 1 = Monday, ..., 4 = Thursday (as input weekday)
    # Standard schedule: Thursday is day 4
    # Delivery time: 2 days
    # Arrival day = (Thursday + 2) % 5
    arrival_weekday = (4 + 2) % 5
    print(f"Answer: {arrival_weekday}")

if __name__ == "__main__":
    solve()
```
```
</details>
- أداة `pyexec` (correction): مدخل `def solve():⏎    weekday = 0  # 0 = Sunday, 1 = Monday, ..., 4 = Thursday (as input weekday)⏎    # Standard schedule: Thursday is day 4⏎    # Delivery time: 2 days⏎    # Arrival day = (Thursday + 2) % 5⏎    arrival_weekday = (4 + 2) % 5⏎    print(f"Answer: {arrival_weekday}")⏎⏎if __name__ == "__main__":⏎    solve() | Orders ship on the company's standard delivery schedule. An order placed on Thursday has a delivery time of 2 days. On which weekday does it arrive? Answer with the weekday only.` ← مخرج `{'ok': True, 'out': 'Answer: 1\n', 'err': ''}`
