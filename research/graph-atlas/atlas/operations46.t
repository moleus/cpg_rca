use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
require "operations46.pl";

my %base=(issue=>'X',repo=>'x',labels=>1,registered=>17);
my %order=(registered=>17,literal=>17,operation=>1,object=>2,rotate=>18,bounded=>9);
my %r=(%base,%order,marked=>1);
my %pin=(pool=>33,order=>'a'x64);
my %p=(%pin,literal_n=>0,operation_n=>1,object_n=>2,rotate_n=>1,map {$_=>'b'x64} ('flags',keys %order));
my %e=(%order,id=>8,literal_flag=>0,operation_flag=>1,object_flag=>1,rotate_flag=>0);
my $before=[{id=>8,registered=>17}];
sub verify {
    my ($ed,$report,$receipt)=@_;
    return eval {check(\%base,\%pin,{%r,%$report},{%p,%$receipt},$before,[{%e,%$ed}]);1};
}
ok verify({},{},{}),'valid promotion';
ok !verify({id=>12},{},{}),'wrong method';
ok !verify({registered=>18},{},{}),'changed baseline';
ok !verify({operation_flag=>0},{},{}),'no supporting flag';
ok !verify({object_flag=>0},{},{}),'nested flags';
ok !verify({rotate=>10},{rotate=>10},{}),'rotation gain without signal';
ok !verify({},{operation=>2},{}),'report disagrees';
ok !verify({},{},{rotate_n=>0}),'unequal mass';
ok !verify({},{},{literal=>'e'x64}),'order changed while inactive';
ok !verify({},{},{pool=>32}),'missing candidate';
done_testing;
