use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $path='results/twentieth-losses.csv';
my $details='results/twentieth-losses-cases.csv';
my $groups=index_by($path,'group');
my $cases=index_by($details,'issue');
my $source=index_by('whole/results/twentieth/evaluation/cases.csv','issue');
is(scalar keys %$cases,39);
is($groups->{separate}{reports},28);
is($groups->{related}{reports},11);
is($groups->{roots_none}{reports},17);
my $evidence=index_by('results/twentieth-mechanisms.csv','issue');
my $pairs=index_by('results/twentieth-pairs.csv','issue');
my %checks;
for my $k(sort keys %$cases){
    my $c=$cases->{$k};
    my $s=delete $source->{$k} or die $k;
    my $ev=delete $evidence->{$k} or die $k;
    my $p=delete $pairs->{$k} or die $k;
    is($ev->{source},"https://github.com/apache/$p->{repo}/commit/$p->{fix}");
    ok($ev->{mechanism} && $ev->{patch_observation});
    for my $field(qw(repo audited panel scope mapped gold registered_hit distant_hit registered distant)){
        is($c->{$field},$s->{$field},"$k $field");
    }
    is($c->{both}+$c->{call_only},$c->{deep_bothcall_targets});
    is($c->{both}+$c->{data_only}+$c->{root_data},$c->{deep_receiver_targets});
    is($c->{both}+$c->{data_only}+$c->{call_only}+$c->{neither}+$c->{on_root},$c->{mapped});
    is($c->{root_data}+$c->{root_only},$c->{on_root});
    ok($c->{promoted}<=$c->{mapped} && $c->{priority}<=$c->{pool});
    ok($c->{receiver_targets}<=$c->{deep_receiver_targets});
    ok($c->{hard_targets}<=$c->{receiver_targets} && $c->{hard_targets}<=$c->{retrieved});
    ok($c->{declared_targets}<=$c->{mapped} && $c->{mapped}<=$c->{gold});
    ok($c->{old_pool}<=$c->{pool} && $c->{hard_pool}<=$c->{old_pool});
    my @tags=('all',$c->{audited}?'separate':'related');
    push @tags,'primary' if $c->{panel};
    for my $g(@tags){
        ++$checks{$g}{reports};
        $checks{$g}{$_}+=$c->{$_} for qw(registered_hit distant_hit gold mapped retrieved promoted);
        ++$checks{$g}{lost_by_pruning} if $c->{mapped} && !$c->{hard_targets};
    }
}
is(scalar keys %$source,0);
is(scalar keys %$pairs,0);
is(scalar keys %$evidence,0);
for my $g(qw(all separate related primary)){
    for my $field(qw(registered_hit distant_hit gold mapped retrieved promoted reports lost_by_pruning)){
        is($groups->{$g}{$field},$checks{$g}{$field}//0,"$g $field");
    }
}
my $w='whole/results/twentieth';
my $witness=index_by("$w/variable-census/paths.csv",qw(issue method_hash view mode));
my (%dist,%witnesses);
for my $e(rows("$w/evaluation/edits.csv")){
    my $d=$e->{deep_receiver};
    push @{$dist{$e->{issue}}},$d>24?-1:$d;
}
for my $id(sort keys %$witness){
    my $p=$witness->{$id};
    my $k=$p->{issue};
    like($p->{method_hash},qr/^[0-9a-f]{64}$/);
    is($p->{matches},1);
    my @path=split / /,$p->{transfers};
    is(scalar @path,$p->{steps}==-1?0:$p->{steps});
    my %counts;
    ++$counts{$_} for @path;
    for my $field(qw(use store load argument return receiver unresolvedReceiver)){
        is($p->{$field},$counts{$field}//0);
    }
    if ($p->{mode} eq 'values'){
        ok(!$p->{receiver} && !$p->{unresolvedReceiver});
        my $q=$witness->{join('/',$k,$p->{method_hash},$p->{view},'receiver')} or die $id;
        ok($p->{steps}<0 || $q->{steps}>0 && $q->{steps}<=$p->{steps});
    } elsif ($p->{mode} eq 'receiver' && $p->{view} eq 'all') {
        push @{$witnesses{$k}},$p->{steps};
    }
}
is(scalar keys %$witness,4*$groups->{all}{mapped});
for my $k(sort keys %$cases){
    is_deeply([sort @{$witnesses{$k}//[]}],[sort @{$dist{$k}//[]}],"$k paths");
}
my $targets=index_by("$w/evaluation/edits.csv",qw(issue id));
my (%from,%reports,%off);
for my $c(rows("$w/context/edits.csv")){
    my $k=$c->{issue};
    my $id="$k/$c->{id}";
    my $e=delete $targets->{$id} or die $id;
    is($c->{both},$e->{deep_receiver},"$id combined");
    is($c->{stack_only},$e->{stack_only},"$id stack");
    for my $mode (qw(log error first_line last_line bracket)) {
        my $joint=$mode eq 'log'?'both':$mode.'_stack';
        my @d=sort {$a<=>$b} grep {$_>0} @$c{$mode,'stack_only'};
        is($c->{$joint},$d[0]//-1,"$id $joint");
    }
    for my $mode (qw(both error log first_line last_line stack_only bracket)){
        next if $c->{$mode}<=0;
        ++$from{$mode};
        next if $e->{role};
        $reports{$mode}{$k}=1;
        push @{$off{$mode}},$id;
    }
}
is(scalar keys %$targets,0);
is_deeply(\%from,{both=>30,error=>1,log=>10,first_line=>5,last_line=>7,stack_only=>22,bracket=>11});
is_deeply($off{log},['MYRIAD-135/405']);
is_deeply([sort @{$off{bracket}}],[qw(MYRIAD-135/405 NETBEANS-586/290638)]);
ok(!exists $off{error} && !exists $off{first_line} && !exists $off{last_line});
ok(grep {$_ eq 'GUACAMOLE-2052/2943'} @{$off{stack_only}});
is_deeply([sort @{$off{both}}],[sort(@{$off{stack_only}},@{$off{log}})]);
is(scalar @{$off{both}},14);
is(scalar keys %{$reports{both}},8);
is(scalar keys %{$reports{stack_only}},7);
done_testing();
