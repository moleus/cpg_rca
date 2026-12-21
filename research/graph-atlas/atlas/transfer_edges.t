use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
require "$FindBin::Bin/transfer_edges.pl";

my $local={op=>'local',edge=>'use',name=>'count',owner=>7,id=>9,line=>4};
my $read={op=>'read',kind=>'local',name=>'count',decl=>9,owner=>12,line=>11};
is_deeply([binding([$local,$read],0)],[qw(local 9 start different 7 12 4 11)],'capture');
my $arg={edge=>'argument',owner=>5,line=>3};
my $param={%$local,op=>'parameter',owner=>12};
my $received={%$read,kind=>'parameter'};
is_deeply([binding([$arg,$param,$received],1)],[qw(parameter 9 argument different 5 12 3 11)],'argument origin');
my $store={%$local,op=>'write',edge=>'store',decl=>9,kind=>'instance',id=>17};
my $load={op=>'instance',edge=>'load',id=>9};
my $field={%$read,kind=>'instance'};
is_deeply([binding([$store,$load,$field],0)],[qw(instance 9 start different 7 12 4 11)],'same declaration');
is((binding([{%$store,owner=>0},$load,$field],0))[3],'unknown','no owner');
for my $nodes ([$local,{%$read,decl=>1}],[$store,{%$load,id=>8},$field],
               [$store,$load,{%$field,kind=>'static'}],[$arg,$local,$read]) {
    eval { binding($nodes,($nodes->[0]{edge} eq 'argument' ? 1 : 0)) };
    like($@,qr/invalid argument|unbound transfer|different field/,'reject incompatible binding');
}
done_testing;
