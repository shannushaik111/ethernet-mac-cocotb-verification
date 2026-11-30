import subprocess
import xml.etree.ElementTree as ET
import random

NUM_RUNS=3
bad_seeds=[]
for i in range(NUM_RUNS):
    seed = random.randint(1,100000) 

    result = subprocess.run(["make", f"RANDOM_SEED={seed}"], capture_output= True, text= True)

    with open (f"run_{seed}.log","w") as f:
        f.write(result.stdout)



    tree = ET.parse("results.xml")

    Passed =[]
    Failed = []

    for tc in tree.iter("testcase"):
        test_name = tc.get("classname") + "." + tc.get("name")
        if tc.find("failure") is None:
            Passed.append(test_name)
        else:
            Failed.append(test_name)


    print("Pass :", len(Passed), "Fail :", len(Failed))

    for t in Passed:
        print ("PASS:" , t)


    for k in Failed:
        print ("FAIL:" , t)
    print(f"Run {i+1}  seed {seed} Pass {len(Passed)} Fail { len(Failed)}")

    if len(Failed) > 0:
        bad_seeds.append(seed)
        for k in Failed:
            print ("Failed",k)
        lines = result.stdout.splitlines()  
        for line in lines:
            if "AssertionError" in line:
                print(" Reason for Failure", line)
        print(f"     repro:  make RANDOM_SEED={seed}")

print(f"TOTAL: {NUM_RUNS - len(bad_seeds)}/{NUM_RUNS} runs clean")

if len(bad_seeds) > 0:
    print("Failing seeds:", bad_seeds)


