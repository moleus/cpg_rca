# frozen_string_literal: true

# Targeted instrumentation of the unsigned MIN overload in the pinned source.
require 'digest'
require 'json'
require 'open3'
require 'tmpdir'

held_out = !!ARGV.delete('--novel-lengths')
sampling = !!ARGV.delete('--sample-budgets')
export_arg = ARGV.find { |arg| arg.start_with?('--emit-events=') }
ARGV.delete(export_arg) if export_arg
abort 'usage: spectrum.rb [--novel-lengths] [--sample-budgets] [--emit-events=PATH] /path/to/3.10.1/MultiValueMode.java' unless ARGV.length == 1
source = File.binread(ARGV.first)
oid = Digest::SHA1.hexdigest("blob #{source.bytesize}\0"+source)
raise 'unexpected upstream release blob' unless oid == '63cfb8e2abe2b261894daf7fba946319bd570496'
lines = source.lines
enum = lines.index { |line| line.match?(/^    MIN \{/) }
signature = 'protected long pick(SortedNumericUnsignedLongValues values) throws IOException {'
start = lines.each_index.find { |i| i > enum && lines[i].strip == signature }
finish = lines.each_index.find { |i| i > start && lines[i] == "        }\n" }
anchors = {}
body = (start+1...finish).map do |i|
  stmt = lines[i].strip
  next '}' if stmt == '}'
  location = i + 1
  anchors[location] = stmt
  if stmt.start_with?('if (')
    cond = stmt.match(/^if \((.*)\) \{$/)[1]
    # Sample the signed operand whenever Java actually evaluates its comparison.
    cond = cond.gsub(/\b(\w+) (>=|>) 0\b/) { "operand(#{location}, #{$1}) #{$2} 0" }
    stmt = "if (decision(#{location}, #{cond})) {"
  end
  "hit(\"line:#{location}\"); #{stmt}"
end.join("\n")
harness = <<~JAVA
  import java.io.*;
  import java.util.*;
  class Coverage {
    static Set<String> seen = new TreeSet<>();
    static void hit(String s) { seen.add(s); }
    static boolean decision(int line, boolean value) { hit("edge:"+line+":"+value); return value; }
    static long operand(int line, long value) { hit("sign:"+line+":"+Long.signum(value)); return value; }
    record Values(long[] data, int[] offset) {
      long nextValue() { return data[offset[0]++]; }
      int docValueCount() { return data.length; }
    }
    static long min(Values values) {
      #{body}
    }
    public static void main(String[] args) throws IOException {
      var input = new BufferedReader(new InputStreamReader(System.in));
      String row;
      while ((row = input.readLine()) != null) {
        long[] inputValues = Arrays.stream(row.split(",")).mapToLong(Long::parseUnsignedLong).toArray();
        Arrays.sort(inputValues);
        seen.clear();
        long result = min(new Values(inputValues, new int[1]));
        System.out.println(Long.toUnsignedString(result) + "|" + String.join(",",seen));
      }
    }
  }
JAVA
domain = [0, 1, 7, 2**53-1, 2**53, 2**63-1, 2**63, 2**63+1, 2**64-1]
seed = 20261201
rng = Random.new(seed)
arrays = if held_out
           Array.new(2000) do
             Array.new(rng.rand(5..12)) do
               case rng.rand(10)
               when 0 then 0
               when 1, 2 then rng.rand(2**63...2**64)
               else rng.rand(1...2**63)
               end
             end
           end
         else
           (1..4).flat_map { |n| domain.repeated_combination(n).to_a }
         end
counts = Hash.new { |hash, key| hash[key] = {fail: 0, pass: 0} }
failures = 0
observations = []
Dir.mktmpdir do |dir|
  path = File.join(dir, 'Coverage.java')
  File.write(path, harness)
  stdout, stderr, status = Open3.capture3('java', path, stdin_data: arrays.map { |a| a.join(',') }.join("\n")+"\n")
  abort stderr unless status.success?
  output = stdout.lines
  raise 'missing observations' unless output.length == arrays.length
  arrays.zip(output).each do |input, line|
    value, seen = line.chomp.split('|')
    failed = Integer(value) != input.min
    failures += 1 if failed
    keys = seen.split(',')
    observations << [failed, keys]
    keys.each { |key| counts[key][failed ? :fail : :pass] += 1 }
  end
end

raise 'instrumentation changed the measured failure count' if !held_out && failures != 55
# Ochiai compares coverage to the independently observed fail/pass outcomes.
scores = counts.to_h do |event, sample|
  score = sample[:fail] / Math.sqrt(failures * (sample[:fail] + sample[:pass]))
  [event, sample.merge(ochiai: score)]
end
fault_line = anchors.find { |_, v| v.include?('min > 0') }.first
if export_arg
  features = counts.keys.sort
  records = arrays.zip(observations).map do |input, (failed, keys)|
    # Stable mask permits keeping repeated execution patterns compact.
    mask = keys.reduce(0) { |bits, key| bits | (1 << features.index(key)) }
    [input.size, failed ? 1 : 0, mask]
  end
  File.write(export_arg.delete_prefix('--emit-events='), JSON.generate({
    cohort: held_out ? 'random-long' : 'finite-boundary',
    git_blob: oid, target: fault_line, sites: anchors.keys, features: features, records: records
  }))
end
views = {}
[%w[line], %w[line edge], %w[line edge sign]].each do |features|
  result = anchors.to_h do |line, stmt|
    candidates = scores.select { |key, _| family, site, = key.split(':'); features.include?(family) && site.to_i == line }
    best_event, evidence = candidates.max_by { |_, stats| stats[:ochiai] }
    evidence ||= {fail: 0, pass: 0, ochiai: 0.0}
    [line, evidence.merge(source: stmt, event: best_event)]
  end
  threshold = result.fetch(fault_line)[:ochiai]
  rank = [1+result.count { |_,s| s[:ochiai] > threshold }, result.count { |_,s| s[:ochiai] >= threshold }]
  views[features.join('+')] = {fault_rank_range: rank, ranking: result.sort_by { |line,s| [-s[:ochiai],line] }.to_h}
end
# Simulate a fixed number of fully instrumented, uniformly sampled requests.
# A replay with no observed failures has no ranking and counts as a miss.
budgets = {}
if sampling
  draws = 400
  [8, 16, 32, 64, 128, 256].each do |budget|
    rng = Random.new(20261202+budget)
    counts_by_view = Hash.new(0)
    draws.times do
      sample = observations.sample(budget, random: rng)
      fail_count = sample.count(&:first)
      if fail_count.zero?
        counts_by_view['no_observed_failure'] += 1
        next
      end
      covered = Hash.new { |hash, event| hash[event] = [0,0] }
      sample.each { |failed, keys| keys.each { |event| covered[event][failed ? 0 : 1] += 1 } }
      by_view = Hash.new { |hash, view| hash[view] = Hash.new(0.0) }
      covered.each do |event, (f,p)|
        channel, line, = event.split(':')
        score = f/Math.sqrt(fail_count*(f+p))
        views.each_key do |view|
          next unless view.split('+').include?(channel)
          by_view[view][line.to_i] = [score, by_view[view][line.to_i]].max
        end
      end
      views.each_key do |view|
        sites = by_view.fetch(view)
        target_score = sites[fault_line]
        first = target_score > 0 && sites.count { |_,n| n >= target_score } == 1
        counts_by_view[view] += 1 if first
      end
    end
    budgets[budget] = {draws: draws, no_observed_failure: counts_by_view['no_observed_failure'],
                       unique_first: views.to_h { |view,_| [view, counts_by_view[view]] }}
  end
end
puts JSON.pretty_generate({scope: 'known-method localization on generated input', git_blob: oid,
                           cohort: held_out ? 'seeded disjoint lengths 5 to 12' : 'finite boundary suite lengths 1 to 4',
                           seed: held_out ? seed : nil,
                           fail: failures, pass: arrays.length-failures, target_line: fault_line, views: views,
                           all_features: scores.sort.to_h, sample_budgets: budgets})
