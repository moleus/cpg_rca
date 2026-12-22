use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
require "specificity48.pl";

is_deeply(counts([0,2,2,4,0]),[5,3,3,1,1]);
is_deeply(cost([1,2,3,4,5],[0,2,2,4,0],[5,3,3,1,1],1),[30,21,24,9,50]);
is_deeply(cost([1,2,3,4,5],[0,2,2,4,0],[5,3,3,1,1],2),[180,147,192,81,500]);
is(worst([1,1,2,3],[0,2]),2);
is(worst([1,1,2,3],[]),0);
is_deeply(common([1,2,3,4,5],[0,2,2,4,0],[5,3,3,1,1]),[480,84,96,27,800]);
my $f='results/specificity48.csv';
open my $h,'-|',$^X,"$FindBin::Bin/specificity48.pl" or die $!;
open my $p,'<',$f or die $!;
{
    local $/;
    ok(<$h> eq <$p>,'complete replay');
}
close $h or die $!;
my @hard=grep {$_->{base} eq 'distant' && $_->{group}=~/^(?:distant|unreached)$/ && $_->{wave} ne 'twentieth'} rows($f);
sub hits {
    my @cases=@_;
    return [scalar(@cases),map {my $a=$_;scalar grep {$_->{$a}>0 && $_->{$a}<=10} @cases}
        qw(prior contract rotated priority specific shift damped dampedShift common commonShift)];
}
is_deeply(hits(@hard),[145,44,47,45,46,47,45,46,45,48,45]);
is_deeply(hits(grep {$_->{separate}} @hard),[101,32,34,33,33,34,33,33,33,35,33]);
done_testing;
