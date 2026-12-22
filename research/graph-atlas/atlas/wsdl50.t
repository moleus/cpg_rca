use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
use List::Util qw(sum0);
require "wsdl50.pl";
is_deeply(declarations(q{<s:definitions xmlns:s="http://schemas.xmlsoap.org/wsdl/">
<s:portType><s:operation name="readLineItem"/></s:portType>
<s:binding><s:operation name="notAnInterface"/></s:binding>
</s:definitions>}),['readLineItem']);
is_deeply(declarations(q{<description xmlns="http://www.w3.org/ns/wsdl">
<interface><operation name="createWorkItem"/></interface></description>}),['createWorkItem']);
is_deeply(declarations('<definitions><portType><operation name="abc"/></portType></definitions>'),[]);
ok(!defined declarations('<broken>'));
ok(!defined declarations('<!DOCTYPE doc><doc/>'));
my $schema=index_by('results/service-contracts.csv',qw(wave issue));
my $cases=index_by('results/wsdl50.csv',qw(wave issue));
is(scalar keys %$cases,10);
is_deeply([map {my $f=$_; sum0(map {$_->{$f}} values %$cases)}
    qw(files unique rejected declarations operations)],[529,487,22,1368,864]);
like($cases->{'twentyfirst/STRATOS-956'}{hashes},qr/\b@{[sha256_hex('undeployServiceGroup')]}\b/);
my ($n,$hits,$loss)=(0,0,0);
for my $file (sort glob 'whole/results/operations46/*-receipts.csv') {
    my ($v)=$file=~m{/([a-z]+)-receipts\.csv$};
    my $base=index_by("whole/results/operations46/$v-reports.csv",'issue');
    for my $r(rows($file)) {
        ++$n;
        my $j="$v/$r->{issue}";
        my $s=$schema->{$j} or die $j;
        next unless $r->{operation_n} && $s->{wsdl};
        my $b=$base->{$r->{issue}};
        ++$hits if $b->{registered}>10 && $b->{operation}<=10;
        ++$loss if $b->{registered}>0 && $b->{registered}<=10 && $b->{operation}>10;
        my $d=delete $cases->{$j} or die $j;
        my @ops=split / /,$d->{hashes};
        my %ops=map {$_=>1} @ops;
        die $j unless $s->{wsdl}==$d->{files} && @ops==$d->{operations} && @ops==keys(%ops)
            && $d->{manifest}=~/^[\da-f]{64}$/ && !(grep {!/^[\da-f]{64}$/} @ops);
    }
}
is_deeply([$n,$hits,$loss,scalar keys %$cases],[445,1,1,0]);
SKIP: {
    skip 'archive WSDL cache needed for complete replay',1 unless $ENV{ARCHIVE_INPUTS};
    open my $h,'-|',$^X,"$FindBin::Bin/wsdl50.pl",$ENV{ARCHIVE_INPUTS} or die $!;
    open my $p,'<','results/wsdl50.csv' or die $!;
    local $/;
    ok(<$h> eq <$p>,'WSDL operation inventory');
    close $h or die $!;
}
done_testing;
