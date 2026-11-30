# frozen_string_literal: true

require 'net/http'
require 'json'
require 'securerandom'
require 'uri'

# Smoke/regression instrument for an ephemeral single-node instance on loopback.
# Ruby JSON retains unsigned 64-bit integers exactly, including sort values.
class Probe
  def initialize(port)
    @http = Net::HTTP.new('127.0.0.1', port, nil)
    @http.open_timeout = 4
    @http.read_timeout = 20
    @index = "rca-sort-#{SecureRandom.hex(6)}"
  end

  def request(verb, path, body = nil)
    req = verb.new(path, 'Content-Type' => 'application/json')
    req.body = JSON.generate(body) if body
    response = @http.request(req)
    raise "#{verb} #{path}: HTTP #{response.code} #{response.body[0, 500]}" unless response.is_a?(Net::HTTPSuccess)
    JSON.parse(response.body)
  end

  def measure(expected_version)
    build = request(Net::HTTP::Get, '/').fetch('version')
    raise "unexpected build #{build}" unless build.fetch('number') == expected_version

    request(Net::HTTP::Put, "/#{@index}", {
      settings: { number_of_shards: 1, number_of_replicas: 0 },
      mappings: { properties: {
        values: { type: 'unsigned_long' }, fixture: { type: 'keyword' }
      } }
    })
    created = true
    rows = []
    unsigned_boundary = 2**63
    fixtures = {
      'low_array' => [[9, 2], [8, 3], [7, 4]],
      'high_scalar' => [[unsigned_boundary+1], [unsigned_boundary+2], [unsigned_boundary+3]],
      'crossing' => [[unsigned_boundary+1, 3], [unsigned_boundary+2, 2], [unsigned_boundary+3, 1]]
    }
    fixtures['reversed_crossing'] = fixtures.fetch('crossing').map(&:reverse)

    fixtures.each do |fixture, documents|
      documents.each_with_index do |values, n|
        request(Net::HTTP::Put, "/#{@index}/_doc/#{fixture}-#{n}", {fixture: fixture, values: values})
      end
    end
    request(Net::HTTP::Post, "/#{@index}/_refresh")

    fixtures.each do |fixture, documents|
      %w[max min].each do |mode|
        desc = mode == 'max'
        query = { size: documents.length, query: {term: {fixture: fixture}},
                  sort: [{ values: {mode: mode, order: desc ? 'desc' : 'asc'} }] }
        raw = request(Net::HTTP::Post, "/#{@index}/_search", query)
        raise 'partial search' if raw.fetch('timed_out') || raw.fetch('_shards').fetch('failed') != 0
        hits = raw.fetch('hits').fetch('hits')
        expected = documents.each_with_index.map do |values, n|
          [ "#{fixture}-#{n}", desc ? values.max : values.min ]
        end.sort_by { |_, value| desc ? -value : value }
        observed = hits.map { |hit| [hit.fetch('_id'), Integer(hit.fetch('sort').first)] }
        sources = hits.to_h { |hit| [hit.fetch('_id'), hit.fetch('_source').fetch('values')] }
        source_ok = documents.each_with_index.all? { |values, n| values == sources["#{fixture}-#{n}"] }
        raise "missing or altered documents in #{fixture}" unless source_ok && hits.length == documents.length

        rows << { fixture: fixture, mode: mode, shard_failures: raw['_shards']['failed'],
                  correct: expected == observed, expected: expected, observed: observed,
                  returned_sources: sources, search_took_ms: raw['took'] }
      end
    end
    { version: build, groups: rows, status: 'measured', scope: 'HTTP search responses on an ephemeral test index' }
  ensure
    request(Net::HTTP::Delete, "/#{@index}") if created
  end
end

if $PROGRAM_NAME == __FILE__
  version, port, path = ARGV
  abort 'usage: ruby probe.rb 2.18.0|2.19.0 PORT OUTPUT.json' unless %w[2.18.0 2.19.0].include?(version) && path
  report = Probe.new(Integer(port)).measure(version)
  File.write(path, JSON.pretty_generate(report) + "\n")
  observed = report.fetch(:groups).reject { |r| r.fetch(:correct) }.map { |r| [r[:fixture], r[:mode]] }.sort
  expected = version == '2.19.0' ? [] : %w[crossing reversed_crossing].product(%w[max min]).sort
  abort "hypothesis contradicted, expected incorrect #{expected}, observed #{observed}. See #{path}" unless observed == expected
  puts "#{version}: #{observed.length}/#{report.fetch(:groups).length} query results disagreed with the integer oracle."
end
