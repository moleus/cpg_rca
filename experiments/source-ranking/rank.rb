# frozen_string_literal: true

require 'json'
require 'open3'
require 'set'

casefile, checkout, id, mode = ARGV
abort 'usage: rank.rb cases.json OpenSearch id path-history|source|local-zero' unless
  ['path-history', 'source', 'local-zero'].include?(mode) && id
spec = JSON.parse(File.read(casefile)).find { |r| r['id'] == id } or abort "unknown case #{id}"
def git(repo, *args)
  stdout, stderr, status = Open3.capture3({'GIT_NO_LAZY_FETCH'=>'1'},'git','-C',repo,*args)
  abort stderr unless status.success?
  stdout.strip
end
version = mode == 'local-zero' ? git(checkout,'rev-parse','HEAD') : spec.fetch('parent')
raise 'local-zero allowed only for pinned regression' if mode == 'local-zero' && id != 'zero-min'
root = 'server/src/main/java/'
files = git(checkout,'ls-tree','-r','--name-only',version,'--',root).lines.map(&:chomp).select { |p| p.end_with?('.java') }
raise 'invalid universe' if files.size < 1000
if mode != 'path-history'
  raise 'checkout not at target' unless git(checkout,'rev-parse','HEAD') == version
  raise 'modified tracked Java sources' unless git(checkout,'diff','--name-only','HEAD','--',root).empty?
  if mode == 'local-zero'
    oid = git(checkout,'rev-parse',"#{version}:#{root}org/opensearch/search/MultiValueMode.java")
    raise 'target differs from release' unless oid == '63cfb8e2abe2b261894daf7fba946319bd570496'
  end
end

def tokens(text)
  text.gsub(/([a-z0-9])([A-Z])/,'\\1 \\2').gsub(/([A-Z])([A-Z][a-z])/,'\\1 \\2').downcase.scan(/[a-z]+|[0-9]+/)
end

def bm25(query, index)
  terms = tokens(query).uniq
  relevant = terms.to_set
  tf = index.transform_values do |words|
    counts = Hash.new(0)
    words.each { |word| counts[word] += 1 if relevant.include?(word) }
    [words.size,counts]
  end
  bm25_counts(terms,tf)
end

def bm25_counts(terms, tf)
  n = tf.size.to_f
  mean = tf.values.sum(&:first)/n
  idf = terms.to_h do |term|
    df = tf.count { |_,(_,cts)| cts.key?(term) }
    [term,Math.log(1+(n-df+0.5)/(df+0.5))]
  end
  tf.to_h do |file,(len,cts)|
    score = cts.sum { |word,freq| idf[word]*freq*2.2/(freq+1.2*(0.25+0.75*len/mean)) }
    [file,score]
  end
end

def positions(scores)
  sorted = scores.select { |_,s| s > 0 }.sort_by { |path,s| [-s,path] }
  i = 0
  ranks = {}
  sorted.chunk { |_,score| score }.each do |_,group|
    range = [i+1, i+group.size]
    group.each { |path,_| ranks[path] = range }
    i += group.size
  end
  ranks
end

def summary(scores, targets)
  order = positions(scores)
  {target_ranks: targets.to_h { |path| [path,order[path]] }, candidates: order.size,
   first_10: order.first(10).to_h}
end

paths = files.to_h { |p| [p,tokens(p.delete_prefix(root+'org/opensearch/').delete_suffix('.java'))] }
methods = {path_symptom: bm25(spec.fetch('symptom'),paths), path_request: bm25(spec.fetch('request'),paths)}
links = {}
if mode != 'path-history'
  words = Set.new(tokens(spec.fetch('request')))
  # Keep the true document length, but retain token occurrences only for the query.
  compact = {}
  names = files.to_h { |p| [p.delete_prefix(root).delete_suffix('.java').tr('/','.'),p] }
  files.each do |p|
    text = File.read(File.join(checkout,p), encoding:'utf-8')
    parts = tokens(text)
    counts = Hash.new(0)
    parts.each { |w| counts[w] += 1 if words.include?(w) }
    compact[p] = [parts.size,counts]
    imports = text.scan(/^import (?!static )([\w.]+);/).flatten
    links[p] = imports.map { |fqn| names[fqn] }.compact.uniq
  end
  scores = bm25_counts(words,compact)
  methods[:source_request] = scores
  ranks = positions(scores)
  shared = Hash.new(0.0)
  # A tied seed votes only if its entire tied group fits in five slots.
  ranks.each do |file,(lo,hi)|
    next if hi > 5 || links[file].empty?
    links[file].each { |to| shared[to] += 1.0/lo/links[file].size }
  end
  referrals = positions(shared)
  methods[:one_hop_imports] = shared
  methods[:source_plus_imports] = scores.to_h do |path,_|
    votes = [ranks[path],referrals[path]].compact
    [path,votes.sum { |(lo,_)| 1.0/(60+lo) }]
  end
end

# Evaluation after scoring. Newly created files are intentionally outside pre-fix retrieval.
targets = spec.fetch('gold').map { |g| "#{root}org/opensearch/#{g}.java" }
absent = targets - files
raise "absent target(s) #{absent}" unless absent.empty?
puts JSON.pretty_generate({id:id,commit:version,parent:spec.fetch('parent'),files:files.size,
                           explicit_import_edges:links.values.sum(&:size),
                           methods:methods.transform_values { |s| summary(s,targets) }})
