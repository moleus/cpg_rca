use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $roots=index_by('whole/results/twentieth/root-counts.csv','issue');
my $obs=index_by('results/twentieth-observations.csv','issue');
my (%groups,%totals,%paths,%prod,%seen);
for my $f(rows('results/type-paths.csv')){
    my $k=$f->{issue};
    is($f->{parent},$roots->{$k}{parent});
    like($f->{file_sha256},qr/^[0-9a-f]{64}$/);
    ok(!$seen{$k,$f->{file_sha256}}++);
    ++$paths{$k};
    $prod{$k}+=$f->{production};
}
for my $r(rows('results/type-anchors.csv')){
    my $k=$r->{issue};
    my $x=delete $roots->{$k} or die $k;
    is_deeply([@$r{qw(repo log_root stack_root positions)}],[@$x{qw(repo logger stack frames)}],$k);
    is($r->{lines},$obs->{$k}{lines});
    is($r->{unique},$paths{$k}//0);
    is($r->{production},$prod{$k}//0);
    is($r->{qualified},$r->{unique}+$r->{missing}+$r->{ambiguous});
    is($r->{body_positions},$r->{shared}+$r->{body_only});
    is($r->{positions},$r->{shared}+$r->{graph_only});
    ok($r->{all_records}>=$r->{positions} && $r->{frame_records}>=$r->{body_positions});
    ok($r->{brackets}<=$r->{rejected});
    $totals{$_}+=$r->{$_} for qw(lines positions all_records body_positions graph_only frame_records body_only rejected brackets qualified unique production);
    next if $r->{log_root} || $r->{stack_root};
    ++$groups{empty};
    ++$groups{brackets} if $r->{brackets};
    ++$groups{prod} if $r->{production};
    ++$groups{file} if $r->{unique};
    ++$groups{frames} if $r->{positions};
}
is(scalar keys %$roots,0);
is_deeply(\%groups,{empty=>17,file=>4,prod=>3,frames=>2});
is_deeply(\%totals,{lines=>205,positions=>441,all_records=>1241,body_positions=>417,graph_only=>24,
    frame_records=>1180,body_only=>0,rejected=>47,brackets=>45,qualified=>49,unique=>17,production=>16});
done_testing();
