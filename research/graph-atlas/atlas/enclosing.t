use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $table='results/enclosing.csv';
my @outer=rows($table);
is(scalar @outer,19);
my %cases=map {$_->{issue}=>1} @outer;
is(scalar keys %cases,16);
my %only;
for my $r (@outer) {
    my $own=0;
    for my $mode (qw(lines gaps)) {
        my @p=split / /,$r->{"outside_$mode"};
        $own+=@p;
        is(scalar(@p)+$r->{"inside_$mode"},$r->{$mode eq 'lines'?'old_lines':'gaps'});
        for my $point (@p) {
            ok($point>=$r->{start} && $point+($mode eq 'gaps')<=$r->{end});
            for my $span (split / /,$r->{nested}) {
                $span=~m{^(\d+)-(\d+)/} or die;
                ok($point<$1 || $point+($mode eq 'gaps')>$2);
            }
        }
    }
    is($r->{classification},$own?'own':'enclosing_only');
    like($r->{hunks},qr/^[0-9a-f]{64}$/);
    like($r->{before},qr/^[0-9a-f]{40}$/);
    like($r->{after},qr/^[0-9a-f]{40}$/);
    isnt($r->{before},$r->{after});
    $only{$r->{issue}}++ unless $own;
}
is_deeply([sort keys %only],[qw(ARROW-17785 BROOKLYN-313 CAUSEWAY-1600 DRILL-3714 PIG-1591 QPID-2349 WAVE-333 WHIRR-363)]);
is_deeply([sort values %only],[(1)x8]);
my $view=index_by('results/nineteenth-reviewed.csv',qw(issue view));
is(scalar keys %$view,24);
for my $k (sort keys %$view) {
    my $row=$view->{$k};
    is(!!$row->{labels},!!length($row->{mass_agreement}));
    next if $row->{view} eq 'all';
    my $ref=$view->{"$row->{issue}/all"};
    cmp_ok($row->{labels},'<=',$ref->{labels});
    for my $model (qw(initialized registered mass_exact mass_wide mass_call mass_data mass_agreement)) {
        cmp_ok($row->{$model},'>=',$ref->{$model}) if $row->{labels};
    }
}
my @separate=grep {$_->{family} eq 'separate'} values %$view;
for my $v (qw(all direct behavior)) {
    my @sample=grep {$_->{view} eq $v} @separate;
    is(scalar @sample,6);
    is(scalar(grep {$_->{labels}} @sample),$v eq 'behavior'?4:6);
    for my $m (qw(registered mass_agreement)) {
        my @hits=map {$_->{issue}} grep {$_->{labels} && $_->{$m}<=10} @sample;
        is_deeply(\@hits,$v eq 'all'?['WAVE-333']:[]);
    }
}
is($view->{'WAVE-333/direct'}{mass_agreement},14);
is($view->{'JOSHUA-287/behavior'}{nearest_call},4);
is($view->{'JOSHUA-287/all'}{nearest_call},2);
is($view->{'WAVE-332/behavior'}{mass_exact},6);
if (my $root=$ENV{ATLAS_MIRRORS}) {
    open my $h,'-|',$^X,"$FindBin::Bin/enclosing.pl",$root or die;
    open my $f,'<',$table or die;
    local $/;
    is(scalar <$h>,scalar <$f>);
    close $h or die;
    close $f or die;
}
done_testing;
