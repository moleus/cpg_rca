use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
require "binding50.pl";

my %before=(issue=>'X',labels=>1,registered=>11,operation=>2);
my %after=(%before,marked=>1,interface=>1,shift=>12);
my %pin=(order=>'a'x64,pool=>22,operation_n=>2);
my %bind=(%pin,manifest=>'b'x64,interface_n=>1,map {$_=>'c'x64} qw(mask interface shift));
my %edit=(id=>7,registered=>11,operation=>2,operation_flag=>1);
my %new=(%edit,interface=>1,shift=>12,interface_flag=>1,shift_flag=>0);
sub accepted {
    my ($delta,$order,$proof,$flag)=@_;
    return eval {verify(\%before,\%pin,\%bind,{%after,%$order},{%bind,%$proof},
        {'X/7'=>{%new,%$delta}},[{%edit,operation_flag=>$flag//1}]);1};
}
ok accepted({},{},{}),'match';
ok !accepted({},{},{},0),'cannot create support';
ok !accepted({registered=>8},{},{}),'unchanged order';
ok !accepted({},{shift=>11},{}),'incorrect best';
ok !accepted({shift=>13},{shift=>13},{}),'excessive displacement';
ok !accepted({shift=>9},{shift=>9},{}),'unmarked gain';
ok !accepted({interface=>3},{interface=>3},{}),'outside promoted set';
ok !accepted({},{},{manifest=>'d'x64}),'wrong source';
ok !accepted({},{},{order=>'d'x64}),'wrong candidates';
ok !accepted({},{marked=>0},{}),'marked labels';
ok !accepted({},{},{interface_n=>3}),'count above original';
done_testing();
