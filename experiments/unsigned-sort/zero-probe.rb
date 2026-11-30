# frozen_string_literal: true

require_relative 'probe'

# The source-level finding makes predictions about the public Search API.
class ZeroProbe < Probe
  def measure(version)
    build = request(Net::HTTP::Get, '/').fetch('version')
    raise "unexpected build #{build}" unless build.fetch('number') == version
    docs = {'a' => [0, 5], 'b' => [2, 3], 'c' => [4, 7]}
    mapping = %w[with_zero positive signed_long].to_h do |field|
      [field, {type: field == 'signed_long' ? 'long' : 'unsigned_long'}]
    end
    request(Net::HTTP::Put, "/#{@index}", {
      settings: {number_of_shards: 1, number_of_replicas: 0},
      mappings: {properties: mapping}
    })
    created = true
    rows = docs.transform_values do |values|
      {'with_zero' => values, 'positive' => values.map { |n| n.zero? ? 1 : n }, 'signed_long' => values}
    end
    rows.each { |id, source| request(Net::HTTP::Put, "/#{@index}/_doc/#{id}", source) }
    request(Net::HTTP::Post, "/#{@index}/_refresh")

    observations = []
    mapping.each_key do |field|
      %w[min max].each do |mode|
        desc = mode == 'max'
        query = {size: rows.size, sort: [{field => {mode: mode, order: desc ? 'desc' : 'asc'}}]}
        raw = request(Net::HTTP::Post, "/#{@index}/_search", query)
        raise 'partial search' if raw.fetch('timed_out') || raw.fetch('_shards').fetch('failed') != 0
        hits = raw.fetch('hits').fetch('hits')
        expected = rows.map { |id, source| [id, desc ? source[field].max : source[field].min] }
                       .sort_by { |_, n| desc ? -n : n }
        observed = hits.map { |h| [h.fetch('_id'), Integer(h.fetch('sort').first)] }
        sources = hits.to_h { |h| [h.fetch('_id'), h.fetch('_source')] }
        raise 'returned documents differ from fixture' unless sources == rows
        observations << {field: field, mode: mode, expected: expected, observed: observed,
                         correct: expected == observed, failed_shards: raw['_shards']['failed']}
      end
    end
    {version: build, documents: rows, observations: observations}
  ensure
    request(Net::HTTP::Delete, "/#{@index}") if created
  end
end

version, port, path = ARGV
abort 'usage: ruby zero-probe.rb VERSION PORT OUTPUT.json' unless path && %w[2.18.0 2.19.0 3.10.1].include?(version)
report = ZeroProbe.new(Integer(port)).measure(version)
File.write(path, JSON.pretty_generate(report) + "\n")
incorrect = report.fetch(:observations).reject { |r| r.fetch(:correct) }.map { |r| [r[:field], r[:mode]] }
expected = version == '2.18.0' ? [] : [['with_zero', 'min']]
abort "observed #{incorrect}; source hypothesis predicted #{expected}" unless incorrect == expected
puts "#{version}: #{incorrect.size}/6 query results disagreed with the integer oracle."
