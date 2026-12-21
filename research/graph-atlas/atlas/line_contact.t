use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
chdir "$FindBin::Bin/.." or die $!;
my $dir='whole/results/line-transfer';
sub replay {
    my ($file,$script,@args)=@_;
    open my $h,'-|',$^X,"atlas/$script.pl",@args or die $!;
    local $/;
    my $actual=<$h>;
    close $h or die "$script failed";
    open my $ref,'<',"results/$file.csv" or die $!;
    is($actual,scalar <$ref>,$file);
    close $ref or die $!;
}
replay('line-replay','line_replay');
replay('line-contact','line_contact',$ENV{SEVENTEENTH_INPUTS}) if $ENV{SEVENTEENTH_INPUTS};
my $summary=index_by('results/line-replay.csv',qw(group model view));
is(scalar keys %$summary,12);
is_deeply([@{$summary->{'historical/registered/any'}}{qw(reports base line_two line_only small tier_oracle data directed mixed)}],
    [228,75,65,75,75,76,163,166,215]);
is_deeply([@{$summary->{'disjoint/registered/any'}}{qw(reports base line_two line_only small tier_oracle data directed mixed)}],
    [157,53,48,53,52,53,105,107,145]);
for my $m (qw(initialized registered)) {
    is_deeply([map { @{$summary->{"development/$m/$_"}}{qw(with_label base line_only shared_union)} } qw(any substantive remote)],
        [10,4,4,5,9,3,4,5,8,1,2,3]);
}
my $w=index_by("$dir/witnesses.csv",qw(issue id));
my $tr=index_by('results/line-contact.csv',qw(issue id));
is_deeply([sort keys %$tr],[sort keys %$w]);
my @method=grep {$_->{role} ne 'other'} values %$tr;
my @reached=grep {$_->{raw_exact}>=0} @method;
is_deeply([scalar keys %$tr,scalar @method,scalar @reached,scalar(grep {$_->{role} eq 'behavior'} @reached)],[43,24,13,7]);
is_deeply([map {my $f=$_;scalar(grep {$_->{$f}} @reached)} qw(local parameter instance static argument return control)],[4,9,10,0,9,10,6]);
is_deeply([sort map {$_->{issue}} grep {$_->{gap_old} eq '0'} @reached],['EAGLE-491']);
is_deeply([sort map {$_->{issue}} grep {$_->{gap_boundary} eq '0'} @reached],[qw(CARBONDATA-2016 SLIDER-905)]);
is_deeply([@{$tr->{'CARBONDATA-94/4635'}}{qw(first_line last_line gap_boundary end_boundary)}],[132,311,5,19]);
my @hops=rows("$dir/hops.csv");
is(scalar @hops,211);
is(sum(map {$_->{raw_exact}+1} values %$tr),scalar @hops);
my @s=grep {$_->{issue} eq 'SLIDER-905' && $_->{id}==5779} @hops;
is_deeply([map {$_->{edge}} @s],[qw(seed load store assign use argument use assign return yield)]);
is_deeply([map {$_->{line}} @s],[38,26,29,29,28,345,343,344,230,252]);
my @x=grep {$_->{issue} eq 'EAGLE-491' && $_->{view} eq 'behavior' && $_->{model} eq 'registered'
    && $_->{arm} eq 'line_only'} rows("$dir/positions.csv");
is(scalar @x,14);
is_deeply([map {$_->{line}} grep {$_->{change} eq 'drop_one' && $_->{net}<0} @x],[114]);
is_deeply([map {$_->{line}} grep {$_->{change} eq 'keep_one' && $_->{after}==1} @x],[114]);
done_testing;
