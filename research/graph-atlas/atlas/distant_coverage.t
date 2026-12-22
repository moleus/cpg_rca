use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $d=index_by('results/strict-depth.csv','issue');
my $s=index_by('results/distant-coverage.csv','group');
my $r=$s->{remote};
is_deeply([@$r{qw(reports parsed declarations boundMethods nodes edges)}],
    [145,193181,1985890,1947041,40017597,53208831],"inventory");
is_deeply([@$r{qw(decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess)}],
    [1984468,1840680,486906,327448,13041937,401897],"declarations and accesses");
is_deeply([@$r{qw(has_values has_receiver has_deep_values has_deep_receiver has_call has_hard)}],
    [24,32,36,58,123,22],"reach");
is_deeply([@$r{qw(syntax_reports varSyntax mapped_syntax unbound ambiguous missing)}],
    [59,2341289,2306994,34295,0,0],"detailed declarations");
is($s->{remote_early}{varSyntax},'',"no syntax extrapolation");
my @reports;
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    push @reports,grep {exists $d->{$_->{issue}} && $d->{$_->{issue}}{group} ne 'near'} rows("whole/results/$w/all-audit.csv");
}
is(scalar @reports,$r->{reports},"reports");
is(scalar(grep {$_->{unvisitedSites}} @reports),67,"missed calls");
is(scalar(grep {$_->{siteUncertain} && $_->{unboundAccess}} @reports),145,"unknowns");
is(scalar(grep {$_->{boundMethods}==$_->{declarations}} @reports),90,"all declarations bound");
my @syn=grep {$_->{repo} eq 'synapse'} @reports;
is(scalar @syn,4,"Synapse distant");
is_deeply([map {my $f=$_; sum(map {$_->{$f}} @syn)} qw(unvisitedSites declarations boundMethods)],
    [31584,50543,26508],"Synapse");
my $j=index_by('whole/results/thirteenth/variable-census/cases.csv',qw(issue view))->{"JDO-246/all"};
is(sum(@$j{qw(var_local_unbound var_parameter_unbound var_field_unbound)}),29118,"JDO syntax");
my @parts=grep {/^remote_(?:[a-z]+nth|[a-z]+th)$/} keys %$s;
is(scalar @parts,8,"eight waves");
for my $k (sort keys %$r) {
    next if $k eq 'group';
    my $total=sum(map {$s->{$_}{$k}||0} @parts);
    is($total,$r->{$k},$k);
}
done_testing();
