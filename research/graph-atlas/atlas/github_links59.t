use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(load_json);
use GithubLinks qw(close_refs history);

my @projects=rows('results/github59.csv');
my $pins=load_json('twentythird.json');
is(scalar @projects,18);
my (%ids,%names,%revs);
for my $p (@projects) {
    my ($k,$repo,$id,$alias,$rev)=@$p{qw(prefix repo repo_id alias revision)};
    is($k,'GH'.uc($alias));
    ok($id=~/^\d+$/ && !$ids{$id}++ && !$names{$repo}++ && !$revs{$rev}++);
    is_deeply(delete $pins->{$k},[$repo,$rev]);
}
is(scalar keys %$pins,0);
for my $case (
    ['fixes #11',[11],0],
    ["subject (#9)\n\nResolves: apache/amoro#5",[5],0],
    ['Fix #1 and #2',[1,2],1],
    ['Closed https://github.com/apache/alias/issues/9',[9],0],
    ['fixes elsewhere/amoro#9',[],1],
    ['closes #42. Fixes #42',[42],0],
    ['closes #42, #37 and #1',[1,37,42],1],
    ['references #6',[],0],
    ['prefixes #8',[],0],
    ['fixes #6a',[],0],
    ["\x60\x60\x60\nfixes #15\n\x60\x60\x60\n> fixes #12\n\x60fixed #5\x60",[],0]
) {
    my ($msg,$expected,$multi)=@$case;
    is_deeply([close_refs($msg,'amoro','alias')],[$expected,$multi],$msg);
}

my @entries=(
    ['','first'],
    ['a','closes #12'],
    ['a','fixes #13'],
    ['a','fixes #13'],
    ['a','resolved #18, #19'],
    ['a','fixed #19'],
    ['a','Revert "fixes #5"'],
    ['a','backport fixes #4'],
    ['b c','closes #7'],
    ['a','fixes #8 and closes #7'],
    ['a','fixed #44']
);
my $s='';
for my $i (0..$#entries) {
    my ($parents,$msg)=@{$entries[$i]};
    $parents=join ' ',map {$_ x 40} split ' ',$parents;
    $s.=join("\t",sprintf('%040x',$i+1),$parents,1600000000,$msg)."\0";
}
open my $f,'<',\$s or die $!;
my ($links,$counts)=history($f,'amoro','alias',sprintf('%040x',1));
is_deeply([sort keys %$links],['12','44']);
is_deeply([@$counts{qw(commits single mentions ambiguous excluded unique repeated)}],[11,9,9,2,2,2,2]);
for my $input (substr($s,0,-1),$s.$s) {
    open my $h,'<',\$input or die $!;
    ok(!eval {history($h,'amoro','alias',sprintf('%040x',1));1});
}
if ($ENV{ARCHIVE_INPUTS}) {
    my $w=$ENV{ARCHIVE_INPUTS};
    open my $h,'-|',$^X,'atlas/later_pins.pl','twentythird.json',"$w/peer-hard-audit.csv","$w/casebook-peer.txt",
        qw(eighteenth nineteenth twentieth twentyfirst twentysecond) or die $!;
    my @screen=<$h>;
    close $h or die 'prior screen';
    is_deeply(\@screen,[map {join(' ',@$_{qw(prefix repo revision)})."\n"} @projects]);
}
done_testing;
