use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $cases (0,1) {
    my $path='results/line-ceiling'.($cases?'-cases':'').'.csv';
    open my $got,'-|',$^X,"$FindBin::Bin/line_ceiling.pl",($cases?('--cases'):()) or die $!;
    open my $ref,'<',$path or die $!;
    local $/;
    is(scalar <$got>,scalar <$ref>,$path);
    close $got or die "$?";
}
my $groups=index_by('results/line-ceiling.csv','group');
is_deeply([@{$groups->{all}}{qw(reports repos parsed declarations gold mapped)}],
    [238,49,312453,3243863,1051,1051],'complete manifests and labels');
is_deeply([@{$groups->{disjoint}}{qw(reports need prior_hit prior_deep prior_line prior_data prior_directed prior_mixed)}],
    [157,126,47,99,100,103,105,145],'archive disjoint transfer');
for my $f (keys %{$groups->{all}}) {
    next if $f eq 'group' || $f eq 'need';
    is($groups->{all}{$f},$groups->{transfer}{$f}+$groups->{seventeenth}{$f},"held apart $f");
}
my ($loss,$gain,%only);
for my $r (rows('results/line-ceiling-cases.csv')) {
    my @seq=@$r{qw(prior_hit prior_deep prior_line prior_data prior_directed prior_mixed)};
    die "$r->{issue} nesting" if grep {$seq[$_-1]>$seq[$_]} 1..$#seq;
    die "$r->{issue} complement" if $seq[-1]+$r->{missed_no_path}!=1;
    $loss++ if $r->{prior_hit} && !$r->{hard_hit};
    $gain++ if !$r->{prior_hit} && $r->{hard_hit};
    $only{$r->{issue}}='line' if !$r->{prior_deep} && $r->{prior_line};
    if (!$r->{prior_line} && $r->{prior_data}) {
        die "$r->{issue} broad" unless $r->{wide_targets};
        $only{$r->{issue}}='wide';
    }
}
is_deeply([$loss,$gain],[35,8],'paired hard filter changes');
is_deeply(\%only,{'ZEPPELIN-3818'=>'line','ODE-177'=>'wide','SUREFIRE-1800'=>'wide','MRELEASE-1022'=>'wide'},
    'extra root choices on prior misses');
my ($n,$labels,$eligible,$deep,$line)=(0)x5;
for my $r (rows('results/seventeenth-reviewed.csv')) {
    next unless $r->{view} eq 'remote';
    ++$n;
    $labels+=$r->{labels};
    $eligible++ if $r->{labels};
    my $p=$r->{prior} && $r->{prior}<=10;
    $deep++ if $p || $r->{receiver};
    $line++ if $p || $r->{receiver} || $r->{exact};
}
is_deeply([$n,$labels,$eligible,$deep,$line],[10,12,8,6,7],'manual behavior sensitivity');
done_testing;
