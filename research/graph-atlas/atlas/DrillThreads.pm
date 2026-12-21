package DrillThreads;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(names groups);
sub names {
    my ($coord,$worker,$helper)=@_;
    for ($coord,$worker,$helper) {
        s{//[^\r\n]*}{}g;
        s{\s+}{}g;
    }
    die "UUID conversion" unless $helper =~ /\Qreturn(newUUID(queryId.getPart1(),queryId.getPart2())).toString();\E/;
    my $factory=qr/QueryIdHelper\.getQueryId\(queryId\)/;
    my $foreman=$coord=~/\.setName\($factory\+":foreman"\)/ ||
        ($coord=~/queryIdString=$factory;/ && $coord=~/\.setName\(queryIdString\+":foreman"\)/);
    my $frag=qr/String\.format\("%s:frag:%s:%s",(?:QueryIdHelper\.)?getQueryId\((fragmentHandle|context\.getHandle\(\))\.getQueryId\(\)\),\1\.getMajorFragmentId\(\),\1\.getMinorFragmentId\(\)\)/;
    my $fragment=$worker=~/\.setName\(newThreadName\)/ &&
        ($worker=~/newThreadName=$frag/ ||
            ($worker=~/newThreadName=QueryIdHelper\.getExecutorThreadName\(fragmentHandle\);/ &&
             $helper=~/getExecutorThreadName\(finalFragmentHandlefragmentHandle\)\{return$frag/));
    return (0+$foreman,0+$fragment);
}
sub groups {
    my ($foreman,$fragment,@lines)=@_;
    my $uuid=qr/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}/;
    my (%seen,%queries);
    my %counts=map {$_=>0} qw(lines tags rejected foreman fragment queries repeated same_foreman same_fragment across_roles across_fragments across_queries);
    for my $l (@lines) {
        next if $seen{$l}++;
        ++$counts{lines};
        my $prefix=substr($l,0,180);
        next unless $prefix =~ s/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b.*$//;
        my @hits=$prefix=~/\[($uuid:(?:foreman|frag:[0-9]+:[0-9]+))\]/g;
        next unless @hits;
        my ($id,$tag)=split /:/,$hits[0],2;
        my $kind=$tag eq 'foreman'?'foreman':'fragment';
        if (@hits!=1 || $id=~/^(?:[0-]+|[f-]+)$/ || !($kind eq 'foreman'?$foreman:$fragment)) {
            ++$counts{rejected};
            next;
        }
        ++$counts{tags};
        ++$counts{$kind};
        ++$queries{$id}{$tag};
    }
    my $prior=0;
    for my $q (values %queries) {
        ++$counts{queries};
        my ($coordinators,$workers)=(delete($q->{foreman})//0,0);
        $counts{same_foreman}+=$_ for 1..($coordinators-1);
        for my $n (values %$q) {
            $counts{same_fragment}+=$_ for 1..($n-1);
            $counts{across_fragments}+=$n*$workers;
            $workers+=$n;
        }
        $counts{across_roles}+=$coordinators*$workers;
        my $total=$coordinators+$workers;
        $counts{repeated}++ if $total>1;
        $counts{across_queries}+=$prior*$total;
        $prior+=$total;
    }
    die "lost events" unless $prior==$counts{tags};
    my $pairs=0;
    $pairs+=$_ for 1..($prior-1);
    $pairs-=$counts{$_} for qw(same_foreman same_fragment across_roles across_fragments across_queries);
    die "lost pairs" if $pairs;
    return \%counts;
}
1;
