cd /tmp/claude-0/-home-user--/2b7ce44a-1028-5293-963e-72e3f25656d1/scratchpad
# كلها بنفس المسائل (test + learn_a + learn_b)، قاعدة بيانات جديدة لكل تشغيل، سجل خام كامل، النموذج واحد بكل مرة (الخادم يسلسل)
python3 run_rb.py dro test - >> rb_baseline.log 2>&1                      # المنسّق الجديد (الموجّه يختار النموذج لكل مرحلة)
python3 run_rb.py baseline_current_r2 test qwen3.5:0.8b >> rb_baseline.log 2>&1   # النسخة الحالية — تشغيل ثاني (رموز + تباين)
python3 run_rb.py dro_nofb test - >> rb_baseline.log 2>&1                 # نفس المنسّق ونفس التسلسل، بدون تغذية راجعة ← أثر التعلّم
python3 run_rb.py baseline_2b test qwen3.5:2b >> rb_baseline.log 2>&1     # أثر النموذج: 2b استدعاء واحد
python3 run_rb.py baseline_4b test qwen3.5:4b >> rb_baseline.log 2>&1     # أثر النموذج: 4b استدعاء واحد
python3 run_rb.py dro_2b test qwen3.5:2b >> rb_baseline.log 2>&1          # أثر المنسّق وحده: نفس 2b داخل المنسّق
echo ALL_DONE >> rb_baseline.log
