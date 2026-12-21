use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
chdir "$FindBin::Bin/.." or die $!;
my $path='results/seventeenth-reviewed.csv';
sub read_all {
    my $mode=shift;
    open my $h,$mode,@_ or die $!;
    local $/;
    my $s=<$h>;
    close $h or die $!;
    return $s;
}
is(read_all('-|',$^X,'atlas/reviewed_roles.pl'),read_all('<',$path));
my $cases=index_by($path,qw(issue view));
is(scalar keys %$cases,30);
my %checks=(
    any=>[10,24,18,11,16,13,4,4,4],
    substantive=>[9,18,15,10,13,11,3,4,4],
    remote=>[8,12,10,5,7,7,1,2,2]
);
for my $name (sort keys %checks) {
    my @all=grep {$_->{view} eq $name} values %$cases;
    is(scalar @all,10);
    my @r=grep {$_->{labels}} @all;
    my @totals=(scalar @r);
    for my $field (qw(labels retrieved values receiver exact)) {
        push @totals,sum(map {$_->{$field}} @r);
    }
    for my $field (qw(prior line_two line_only)) {
        push @totals,scalar grep {$_->{$field}<=10} @r;
        is(scalar(grep {($_->{$field} eq '') != !$_->{labels}} @all),0);
    }
    is_deeply(\@totals,$checks{$name},$name);
}
is_deeply([sort map {$_->{issue}} grep {$_->{view} eq 'remote' && !$_->{labels}} values %$cases],
    [qw(CARBONDATA-2646 SLIDER-1236)]);
for my $q (qw(CARBONDATA-94 EAGLE-491)) {
    is($cases->{"$q/remote"}{prior},18);
}
my @trace=grep {$_->{issue} eq 'CARBONDATA-94' && $_->{view} eq 'all' && $_->{mode} eq 'values' && $_->{method}=~/ checkCSVAndRequestedTableColumns$/}
    rows('whole/results/seventeenth/followup/locations.csv');
is(scalar @trace,1);
is_deeply([@{$trace[0]}{qw(start intersects by_insertion)}],[311,0,0]);
done_testing;
