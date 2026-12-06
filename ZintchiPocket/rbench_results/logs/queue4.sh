cd /tmp/claude-0/-home-user--/2b7ce44a-1028-5293-963e-72e3f25656d1/scratchpad
while ! grep -q ALL_DONE rb_baseline.log; do sleep 60; done
# K = متوسط استدعاءات المنسّق على 2b لنفس المسائل (مقاس، مو مختار)
K=$(python3 -c "
import json; r=json.load(open('/home/user/-/ZintchiPocket/rbench_results/dro_2b_test.json'))['records']
r=[x for x in r if not (x['kind']=='learn' and x['phase']=='a')]; print(max(2, round(sum(x['llm_calls'] for x in r)/len(r))))")
echo "vote K=$K" >> rb_baseline.log
K=$K python3 run_rb.py vote_2b test qwen3.5:2b >> rb_baseline.log 2>&1
echo VOTE_DONE >> rb_baseline.log
