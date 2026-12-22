use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);
require "event_clock47.pl";
my $a='2026-03-01 05:00:00Z INFO';
my $b='2026-03-01 06:00:00+0100 WARN';
my $c='2026-03-01 06:00:00.001+0100 WARN';
my $trace='a'x32;
my $span='b'x16;
my $hdr="traceparent=00-$trace-$span-01";
my $tag="Trace ID: $trace spanId=$span";
my $one="$a $tag";
is_deeply([paired($one,$one)],[(0)x11],'duplicate');
is_deeply([paired($one,"$b $tag")],[0,1,0,(0)x6,1,0],'equal instants');
is_deeply([paired($one,"$c $hdr")],[0,1,1,(0)x8],'parent span need not be local');
is_deeply([paired($one,"$c $tag")],[0,1,1,(0)x6,1,1],'same trace and span');
is_deeply([paired($one,"$c spanId=$span")],[(0)x11],'missing trace');
is_deeply([paired($one,"$c $tag trace_id=other")],[1,(0)x10],'multiple values');
is_deeply([paired($one,"$c traceparent=00-$trace-0000000000000000-01")],[(0)x11],'empty parent');
is_deeply([paired("$a requestId=abcde","$b request id=abcde","$c invocationId=abcde")],
    [0,0,0,1,0,(0)x6],'namespace separation');
is_deeply([paired("$a invocationId=zzzzz","$c invocation_id=zzzzz")],
    [(0)x7,1,1,0,0],'invocation');
is_deeply([paired("$a correlationId=zzzzz","$c correlation-id=zzzzz")],
    [(0)x5,1,1,0,0,0,0],'correlation');
my $table=index_by('results/event-clock47.csv',qw(wave issue));
my @all=values %$table;
my @hard=map {$table->{"$_->{wave}/$_->{issue}"}} grep {$_->{wave} ne 'twentieth' && $_->{difficult}}
    rows('results/writer-opportunities.csv');
my @new=grep {$_->{wave} eq 'twentyfirst'} @all;
sub totals {
    my @rows=@_;
    return [scalar(@rows),sum0(map {$_->{lines}} @rows),sum0(map {$_->{distinct}} @rows),
        scalar(grep {$_->{distinct}>=2} @rows),scalar(grep {$_->{dated}>=2} @rows),
        scalar(grep {$_->{zoned}>=2} @rows),scalar(grep {$_->{shared}} @rows)];
}
is_deeply(totals(@all),[626,5464,4433,380,162,2,29]);
is_deeply(totals(@hard),[145,1001,878,95,58,0,18]);
is_deeply(totals(@new),[178,2498,1794,112,30,1,2]);
is_deeply([sort map {$_->{issue}} grep {$_->{zoned}>=2 && $_->{zoned}==$_->{finished}} @all],
    [qw(MBUILDCACHE-80 MRELEASE-1022)]);
for my $col(qw(named timed times trace request correlation invocation span)) {
    is(sum0(map {$_->{$col}} @all),0,$col);
}
if ($ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,"$FindBin::Bin/event_clock47.pl",$ENV{ARCHIVE_INPUTS} or die $!;
    open my $f,'<','results/event-clock47.csv' or die $!;
    local $/;
    ok(<$h> eq <$f>,'all archives');
    close $h or die $!;
}
done_testing;
