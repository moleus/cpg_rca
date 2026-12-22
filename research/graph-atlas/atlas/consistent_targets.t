use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
my @all=rows('results/consistent-targets.csv');
is scalar(@all),1051;
my (%keys,%g);
for my $e (@all) {
    my ($k,$id,$rank,$a,$b,$bad)=@$e{qw(issue id rank original consistent first_mismatch)};
    die if $keys{"$k/$id"}++ || $rank<1 || $a==0 || $b==0 || $bad && $a<1;
    die if $b>0 && $a>$b || !$bad && $a!=$b;
    my $p=$g{$e->{overlap}}{$k}||={};
    $p->{base}++ if $rank<=10;
    $p->{raw}++ if $a>0;
    $p->{first}++ if $a>0 && !$bad;
    $p->{valid}++ if $b>0;
    $p->{bounded}++ if $b>0 && $b<=24;
}
for my $row ([disjoint=>157,53,77,47,59,47,101,78,87],
             [shared=>71,22,51,31,44,27,58,40,52]) {
    my ($name,@want)=@$row;
    my @cases=values %{$g{$name}};
    my @counts=(scalar @cases);
    for my $field (qw(base raw first valid bounded)) {
        push @counts,scalar grep {$_->{$field}} @cases;
    }
    for my $field (qw(raw first valid)) {
        push @counts,scalar grep {$_->{base} || $_->{$field}} @cases;
    }
    is_deeply \@counts,\@want,$name;
}
my @x=grep {$_->{first_mismatch} && $_->{overlap} ne 'development'} @all;
is scalar(@x),235;
is scalar(grep {$_->{consistent}>0} @x),103;
is scalar(grep {$_->{consistent}==$_->{original}} @x),16;
my @short=grep {$_->{original}<=24} @x;
is scalar(@short),82;
is scalar(grep {$_->{consistent}>24} @short),28;
is scalar(grep {$_->{consistent}<0} @short),41;
is scalar(grep {$_->{consistent}>0 && $_->{consistent}<=24} @short),13;
done_testing;
