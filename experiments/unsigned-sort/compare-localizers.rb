# frozen_string_literal: true

require 'json'

METHODS = %w[Ochiai Tarantula DStar2 rate_difference beta_shrinkage].freeze
VIEWS = [%w[line], %w[line edge], %w[line edge sign]].freeze
PERMUTATIONS = 1999
DRAWS = 400
STRENGTH = 10.0

def scores(f, p, failures, passes)
  return [0.0]*METHODS.size if f.zero?
  f_rate = f.to_f/failures
  p_rate = p.to_f/passes
  prior = failures.to_f/(failures+passes)
  denom = p+(failures-f)
  [
    f/Math.sqrt(failures*(f+p)),
    f_rate/(f_rate+p_rate),
    denom.zero? ? Float::INFINITY : f.to_f**2/denom,
    [f_rate-p_rate, 0].max,
    [(f+STRENGTH*prior)/(f+p+STRENGTH)-prior,0].max
  ]
end

def cmp(a, b)
  return 0 if a == b
  return a <=> b unless a.finite? && b.finite?
  return 0 if (a-b).abs <= 1e-12*[a.abs,b.abs,1].max
  a <=> b
end

def printable(value)
  value.finite? ? value.round(8) : 'Infinity'
end

# Sparse counts by execution mask. Unobserved sites keep a zero score.
def histogram(records)
  counts = Hash.new(0)
  records.each { |_,_,mask| counts[mask] += 1 }
  counts
end

def to_event_counts(hist, mask_events, n)
  counts = Array.new(n,0)
  hist.each { |mask,hits| mask_events.fetch(mask).each { |i| counts[i] += hits } }
  counts
end

def ranking(fail_hist, all_hist, spec)
  total = all_hist.values.sum
  failures = fail_hist.values.sum
  return nil if failures.zero? || failures == total
  n = spec[:features].size
  failed = to_event_counts(fail_hist,spec[:mask_events],n)
  covered = to_event_counts(all_hist,spec[:mask_events],n)
  local = failed.each_index.map { |i| scores(failed[i],covered[i]-failed[i],failures,total-failures) }
  rows = {}
  VIEWS.each do |allowed|
    best = Array.new(METHODS.size) { Array.new(spec[:sites].size,0.0) }
    spec[:features].each_with_index do |(family,site),idx|
      next unless allowed.include?(family)
      METHODS.each_index { |m| best[m][site] = [best[m][site],local[idx][m]].max }
    end
    METHODS.each_with_index do |method,m|
      target = best[m][spec[:target]]
      range = [1+best[m].count { |s| cmp(s,target) > 0 }, best[m].count { |s| cmp(s,target) >= 0 }]
      rows[[allowed.join('+'),method]] = [target, best[m].max, range]
    end
  end
  rows
end

def report(data)
  records = data.fetch('records')
  sites = data.fetch('sites')
  features = data.fetch('features').map do |key|
    family, site, = key.split(':')
    [family,sites.index(Integer(site))]
  end
  totals = histogram(records)
  spec = {sites: sites, features: features, target: sites.index(data.fetch('target')),
          mask_events: totals.keys.to_h { |mask| [mask, features.each_index.select { |i| mask[i] == 1 }] }}
  positives = records.select { |_,f,_| f==1 }
  measured = ranking(histogram(positives),totals,spec)
  strata = records.group_by(&:first).values.map do |group|
    [group.map(&:last),group.count { |_,f,_| f==1 }]
  end

  rng = Random.new(261201510)
  exceed = Hash.new(0)
  unique_under_null = Hash.new(0)
  PERMUTATIONS.times do
    # Conditional randomization: preserve observed failure count at each input length.
    fails = Hash.new(0)
    strata.each { |masks,count| masks.sample(count,random:rng).each { |m| fails[m]+=1 } }
    ranking(fails,totals,spec).each do |key,(_,null_max,range)|
      exceed[key]+=1 if cmp(null_max,measured.fetch(key)[0]) >= 0
      unique_under_null[key]+=1 if range == [1,1]
    end
  end
  experiments = measured.map do |key,(score,max,rank)|
    {telemetry:key[0], formula:key[1], rank:rank, target_score:printable(score), highest:printable(max),
     null_unique_first:unique_under_null[key], null_max_exceeds_target:exceed[key],
     adjusted_for_sites_p:(1+exceed[key]).to_f/(PERMUTATIONS+1)}
  end
  budgets = {}
  [8,16,32,64,128,256].each do |budget|
    rng = Random.new(20261202+budget)
    wins = Hash.new(0)
    unavailable = 0
    DRAWS.times do
      subset = records.sample(budget,random:rng)
      subset_fails = subset.select { |_,f,_| f==1 }
      results = ranking(histogram(subset_fails),histogram(subset),spec)
      if results.nil?
        unavailable+=1
        next
      end
      results.each { |key,(_,_,range)| wins[key]+=1 if range == [1,1] }
    end
    budgets[budget] = {without_both_outcomes:unavailable, unique_first:VIEWS.to_h { |view|
      [view.join('+'),METHODS.to_h { |m| [m,wins[[view.join('+'),m]]] }]
    }}
  end
  {cohort:data.fetch('cohort'), git_blob:data.fetch('git_blob'), size:records.size, failures:positives.size,
   sites:sites.size, event_types:features.size, target:data.fetch('target'), tests:experiments, budgets:budgets}
end

# Bound information available to any deterministic classifier of these event sets.
# Pool by event names because each cohort may observe a different feature dictionary.
def signatures(data, families)
  counts = Hash.new { |h,k| h[k] = [0,0] }
  keys = {}
  data.fetch('records').each do |_,failed,mask|
    key = keys[mask] ||= data.fetch('features').each_with_index.select { |name,i|
      mask[i] == 1 && families.include?(name.split(':').first)
    }.map(&:first).sort
    counts[key][failed] += 1
  end
  counts
end

def separation(training, test)
  VIEWS.to_h do |families|
    first,second = [training,test].map { |d| signatures(d,families) }
    ambiguity = [first,second].map do |counts|
      mixed = counts.values.select { |pass,fail| pass > 0 && fail > 0 }
      {patterns: counts.size, mixed_patterns: mixed.size,
       pass_in_mixed: mixed.sum(&:first), fail_in_mixed: mixed.sum(&:last),
       minimum_classification_errors: counts.values.sum(&:min)}
    end
    correct_pass = correct_fail = abstained = 0
    second.each do |key,(pass,fail)|
      train = first[key]
      if train[0] == train[1]
        abstained += pass+fail
      elsif train[0] > train[1]
        correct_pass += pass
      else
        correct_fail += fail
      end
    end
    [families.join('+'), {within_cohort: ambiguity, train_finite_test_long: {
      correct_pass:correct_pass, correct_fail:correct_fail, abstained:abstained}}]
  end
end

# Test the explicitly specified zero-denominator convention.
raise 'DStar2 perfect event' unless scores(3,0,3,7)[2] == Float::INFINITY
raise 'zero support' unless scores(0,0,3,7).all?(&:zero?)
abort 'usage: compare-localizers.rb finite-events.json random-events.json' unless ARGV.length == 2
data = ARGV.map { |file| JSON.parse(File.read(file)) }
raise 'expected distinct cohorts on same release' unless data.map { |c| c['cohort'] }.uniq.size == 2 && data.map { |c| c['git_blob'] }.uniq.size == 1
puts JSON.pretty_generate({permutations:PERMUTATIONS, sample_repetitions:DRAWS, prior_strength:STRENGTH,
                           cohorts:data.map { |d| report(d) },
                           event_set_information:separation(data.find { |d| d['cohort']=='finite-boundary' },
                                                            data.find { |d| d['cohort']=='random-long' })})
