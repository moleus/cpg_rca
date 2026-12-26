# feature tables of all bugs of one pack: the frozen code (made by run 51873863960), the clean code, the clean code that reads the right side of an assignment twice
export JAVAGRAPH_CACHE=$PWD/cache
/usr/bin/time -f "clean %U s %M KB" python -m benchmarks.defects4j.experiment tables tables-clean packs/*.zip | tail -1
mkdir twice; cp -r src benchmarks .github twice/; cd twice; python .github/verify/twice.py
/usr/bin/time -f "twice %U s %M KB" python -m benchmarks.defects4j.experiment tables ../tables-twice ../packs/*.zip | tail -1; cd ..
echo "=== frozen -> clean that reads twice"; python .github/verify/compare.py frozen tables-twice
echo "=== frozen -> clean"; python .github/verify/compare.py frozen tables-clean
