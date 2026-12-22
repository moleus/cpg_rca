use strict;
use warnings FATAL => 'all';
use Test::More;
use Digest::SHA qw(sha256_hex);
use FindBin;
use lib $FindBin::Bin;
use Overlap71 qw(pack_rows compare_rows);

my ($x,$y,$z)=map {$_ x 40} qw(a b c);
my $one={fields_sha256=>sha256_hex('s'),raw_sha256=>sha256_hex('log'),words_sha256=>sha256_hex('words'),
         source_sha256=>sha256_hex($x),before=>$x,after=>$y,files=>1};
my $two={%$one,fields_sha256=>sha256_hex('different'),words_sha256=>'',before=>$y,after=>$z,source_sha256=>sha256_hex($y)};
my $none={%$one,raw_sha256=>sha256_hex('2'),source_sha256=>'',before=>'',after=>'',files=>0};
my $old={%$two,fields_sha256=>''};
my @panel=($one,$two,$none);
my $expected=join("\n",'fields,1,0,3,3,3,0,2','raw,1,1,3,3,3,2,2','words,1,0,3,2,2,0,2',
    'source,1,1,3,2,2,1,1','after,1,1,3,2,2,1,1')."\n";
for my $w (12,64) {
    my $wire=pack_rows(\@panel,$w);
    is(compare_rows([$old],$wire,3,$w),$expected,"cross version and empty fields $w");
    ok(!eval {compare_rows([$old],$wire,2,$w)},'bad count');
    ok(!eval {compare_rows([$old],"$wire.",3,$w)},'extra column');
    ok(!eval {compare_rows([$old],substr($wire,1),3,$w)},'truncation');
    ok(!eval {compare_rows([$old],$wire,3,8)},'invalid width');
    ok(!eval {pack_rows([{%$one,source_sha256=>sha256_hex($y)}],$w)},'wrong preimage');
    ok(!eval {pack_rows([{%$one,before=>"$x $x",files=>2}],$w)},'repeated object');
    ok(!eval {pack_rows([{%$one,after=>''}],$w)},'lost after image');
    ok(!eval {pack_rows([{%$one,files=>0}],$w)},'bad file count');
}
my $one_more={%$one,raw_sha256=>substr($one->{raw_sha256},0,12).('0' x 52)};
like(compare_rows([$one_more],pack_rows([$one],12),1,12),qr/^raw,1,1,1,1,1,1,0$/m,'prefix hit is a possible duplicate');
like(compare_rows([$one_more],pack_rows([$one],64),1,64),qr/^raw,1,1,1,1,1,0,0$/m,'use full digests for a positive');
done_testing();
