use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);

my $schema=index_by('results/service-contracts.csv',qw(wave issue));
my $clock=index_by('results/event-clock47.csv',qw(wave issue));
my %edits;
for my $r (grep {$_->{difficult}} rows('results/panel-route-edits.csv')) {
    push @{$edits{"$r->{wave}/$r->{issue}"}},[@$r{qw(id registered calls data)}];
}
my $fresh=index_by('results/twentyfirst-target-reports.csv','issue');
for my $r (rows('whole/results/twentyfirst/evaluation/edits.csv')) {
    next unless $fresh->{$r->{issue}}{primary};
    push @{$edits{"twentyfirst/$r->{issue}"}},[@$r{qw(id registered deep_bothcall deep_receiver)}];
}
my %flow;
for my $v(qw(seventeenth eighteenth nineteenth twentieth twentyfirst)) {
    $flow{$v}=index_by("results/$v-flow43-issues.csv",qw(issue view mode));
}
print join(',',qw(wave issue repo edits rank hit rule shortField shortLocal short deep long
    hitOrField hitOrShort hitOrDeep hitOrRule combined schema wsdl dated zoned shared traceTime)),"\n";
for my $r (grep {$_->{recentDifficult}} rows('results/activation49.csv')) {
    my ($v,$k,$repo)=@$r{qw(wave issue repo)};
    my $j="$v/$k";
    my $b=delete $edits{$j} or die $j;
    my ($s,$c,$p)=($schema->{$j},$clock->{$j},$flow{$v}{"$k/all/receiver"});
    die "$k inputs" unless $p && $p->{panel} && $p->{difficult} &&
        $s->{repo} eq $repo && $c->{repo} eq $repo && $c->{lines}==$r->{logs};
    my %id;
    for my $e (@$b) {
        die "$k edit" unless $e->[0]=~/^\d+$/ && !$id{$e->[0]}++ && $e->[1]>0 &&
            ($e->[2]==-1 || $e->[2]>=3) && ($e->[3]==-1 || $e->[3]>0);
    }
    my $rank=min(map {$_->[1]} @$b);
    my $hit=int($rank<=10);
    my $short=grep {$_->[3]>0 && $_->[3]<=24} @$b;
    my $deep=grep {$_->[3]>0} @$b;
    my $long=grep {$_->[3]>24} @$b;
    my ($field,$local)=@$p{qw(field localOrParamOnly)};
    die "$k alignment" unless $hit==$r->{registered} && @$b==$p->{edits} &&
        !$p->{unmapped} && $short==$p->{reached} && $deep==$short+$long &&
        $short==$field+$local+$p->{noUseOrField};
    my $rule=$r->{triggered};
    my @upper=map {($hit || $_ ? 1 : 0)} ($field,$short,$deep,$rule,$deep || $rule);
    die "$k rule" unless $upper[3]==$r->{ceiling};
    my $trace=grep {$c->{$_}} qw(traceTime requestTime invocationTime correlationTime spanTime);
    print join(',',$v,$k,$repo,scalar @$b,$rank,$hit,$rule,$field,$local,$short,$deep,$long,
        @upper,@$s{qw(total wsdl)},@$c{qw(dated zoned shared)},$trace),"\n";
}
die 'missing case' if %edits;
