use strict;
use warnings FATAL => 'all';
use Test::More;
use List::Util qw(sum);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);

my $path="results/remote-panel.csv";
open my $run,'-|',$^X,"atlas/remote_panel.pl" or die $!;
open my $table,'<',$path or die $!;
my @actual=<$run>;
ok(close($run),'rebuilt panel');
my @expected=<$table>;
close $table or die $!;
is_deeply(\@actual,\@expected,'every report');
my @r=rows($path);
my %projects=map {$_->{repo}=>1} @r;
is(scalar keys %projects,12,'repositories');
my %amount=(parsed=>37976,declarations=>330920,pool=>330920,boundMethods=>327625,unmatched=>0,
    syntax=>169,unvisitedSites=>0,siteUncertain=>517822,unboundAccess=>78180,
    decl_local=>374740,decl_parameter=>341241,decl_instance=>109968,decl_static=>56337);
for my $f (sort keys %amount) {
    is(sum(map {$_->{$f}} @r),$amount{$f},$f);
}
my %count=(gold=>[55,25],retrieved=>[41,22],declared_targets=>[55,25],target_expr=>[55,25],
    mapped=>[55,25],values_targets=>[22,12],receiver_targets=>[28,14],deep_receiver_targets=>[29,15],
    deep_bothcall_targets=>[49,24],hard_targets=>[24,13],local=>[7,4],parameter=>[20,10],instance=>[15,9],
    static=>[1,1],field_free=>[12,6],field_free_calls=>[12,6],crossing_flag=>[9,4],field_free_simple=>[3,3],
    local_or_parameter=>[9,4],unresolvedReceiver=>[2,2]);
for my $f (sort keys %count) {
    is_deeply([sum(map {$_->{$f}} @r),scalar grep {$_->{$f}} @r],$count{$f},"edits and reports $f");
}
sub hit { return $_[0]>0 && $_[0]<=10 }
for my $g ('all','outside') {
    my @a=grep {$g eq 'all' || $_->{outside}} @r;
    my @hits=map {my $f=$_; scalar grep {hit($_->{$f})} @a} qw(initialized hard rank);
    my @caps=map {my $f=$_; scalar grep {hit($_->{$f}) || $_->{deep_receiver_targets}} @a} qw(initialized rank);
    my @mixed=grep {hit($_->{rank}) || $_->{deep_bothcall_targets}} @a;
    is_deeply([scalar @a,@hits,@caps,scalar @mixed],$g eq 'all'?[25,7,4,8,18,17,24]:[21,5,2,6,14,13,20],$g);
}
is_deeply([map {$_->{issue}} grep {hit($_->{rank}) && !hit($_->{initialized})} @r],[qw(OODT-7 FOP-3129)],'gains');
is_deeply([map {$_->{issue}} grep {!hit($_->{rank}) && hit($_->{initialized})} @r],[qw(CELEBORN-2248)],'loss');
done_testing();
