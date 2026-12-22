use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Choose63 qw(family kind choose hit arms);

is family('maven-scm'),family('maven-surefire'),'shared build family';
is family('httpasyncclient'),family('httpcomponents-client'),'aliases';
is family('directory-ldap-api'),family('directory-server'),'related';
is_deeply [map {kind(@$_)} ([0,0],[1,0],[0,2],[5,4])],[qw(neither logs frames both)];
ok !hit(0) && hit(1) && hit(10) && !hit(11);
sub example {
    my ($f,$kind)=@_;
    my %r=map {$_=>12} arms();
    return {%r,family=>$f,kind=>$kind,registered=>9,registered_data5=>8};
}
my @train=map {example($_,'logs')} qw(a a b c);
is_deeply [choose([],'c','logs')],['distant',0,0,0];
is_deeply [choose([@train[0,1,2]],'b','logs')],['distant',0,2,1],'one large family cannot decide';
is_deeply [choose(\@train,'c','logs')],['registered',1,3,2],'stable improvement and tie order';
$train[3]{$_}=1 for arms();
is_deeply [choose(\@train,'c','logs')],['registered',1,3,2],'excluded labels hidden';
is_deeply [choose(\@train,'c','frames')],['distant',0,0,0];
push @train,{%{example('d','logs')},distant=>1,registered=>11,registered_data5=>11};
is_deeply [choose(\@train,'c','logs')],['distant',0,4,3],'loss cancels gain';
for my $name (qw(chooser63 gaps63)) {
    my $out=qx{$^X atlas/$name.pl};
    is $?,0,"$name exit";
    open my $f,'<',"results/$name.csv" or die $!;
    is $out,do {local $/; <$f>},"$name byte replay";
}
my $d=index_by('results/gaps63.csv','group');
is_deeply [@{$d->{all}}{qw(reports edits any8 any10 missing checked unchecked calls isolated)}],
          [145,650,46,50,95,27,14,41,13];
is_deeply [@{$d->{separate}}{qw(reports edits any8 any10 checked)}],[101,488,34,37,9];
my @rows=rows('results/chooser63.csv');
is scalar(@rows),445;
is scalar(grep {$_->{groupArm} ne 'distant' || $_->{globalArm} ne 'distant'} @rows),0;
my @late=grep {$_->{difficult} && $_->{cohort} eq 'later'} @rows;
is scalar(@late),8;
is scalar(grep {$_->{any8}} @late),3;
is scalar(grep {length $_->{any10}} @late),3;
is scalar(grep {($_->{wave} eq 'twentyfirst') == !!length $_->{any10}} @rows),0;
done_testing;
