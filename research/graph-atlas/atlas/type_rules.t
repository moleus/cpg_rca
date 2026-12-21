use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json digest);
use ReportChannels qw(observations);
use TypedContinuation qw(conversions diagnostics);
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH} = $ENV{GIT_NO_REPLACE_OBJECTS} = 1;

my $h='[ERROR] Failed. Errors:';
my $d='Error in expression at index -1.  Error: Missing function implementation: [castDEST(SOURCE-REQUIRED)].';
is_deeply(conversions("$h\n\n$d"),['SOURCE->DEST']);
is_deeply(conversions("Errors:\n\n$d"),[]);
is_deeply(conversions("$h\nprose\n$d"),[]);
is_deeply(conversions("$h\n\n[INFO] next\n\n$d"),[]);
is_deeply(conversions("[ERROR] unrelated\n\n$d"),[]);
is_deeply(conversions("Suppressed: test.BadException: Errors:\n\n$d"),[]);
is_deeply(conversions("$h\r\n\r\n$d"),['SOURCE->DEST']);
my $other=$d=~s/castDEST/round/r;
is_deeply(conversions("$h\n\n$other"),[]);
is_deeply(diagnostics("$h\n\n$other"),[{line=>3,signature=>'round(SOURCE-REQUIRED)',transfer=>''}]);

my $pairs=index_by('results/fourteenth-pairs.csv','issue');
my %checks=('DRILL-2590'=>[qw(BIT BIGINT),154,551,786], 'DRILL-3554'=>[qw(TIME TIMESTAMP),429,404,768]);
my $screen=index_by('results/typed-observations.csv','issue');
is(scalar keys %$screen,288);
my %skip=map {$_->{issue}=>1} grep {$_->{label} eq 'unassessed'} rows('results/failed-cases.csv');
$skip{'QPID-8477'}=1;
my @expected=sort map {$_->{issue}} grep {$_->{primary} && !$skip{$_->{issue}}} rows('results/explicit-types.csv');
is_deeply([sort keys %$screen],\@expected);
is_deeply([sort grep {$screen->{$_}{messages}} @expected],[sort keys %checks]);
for my $q (@expected) {
    die $q if $screen->{$q}{casts}>$screen->{$q}{messages} || $screen->{$q}{unique_casts}>$screen->{$q}{casts};
}
for my $q (keys %checks) {
    is_deeply([@{$screen->{$q}}{qw(wave messages casts unique_casts)}],['fourteenth',4,4,1]);
}
my @paths=grep {$_->{view} eq 'all' && $_->{primary} && $_->{mode} eq 'receiver' && $_->{static}}
    rows('whole/results/fourteenth/variable-census/paths.csv');
is_deeply([sort map {$_->{issue}} @paths],[sort keys %checks]);
for my $p (@paths) {
    my ($f,$t,$direct,$reverse,$read)=@{$checks{$p->{issue}}};
    is($p->{steps},24);
    my @pts=map {s/^\d+@.*\.java://r} split / \| /,$p->{points};
    is_deeply([@pts[0..2]],['47/write/rules','37/static/rules',"$read/read/rules"]);
    ok(!grep { /^(?:$direct|$reverse)\// } @pts);
}
my $cache=$ENV{FOURTEENTH_INPUTS};
if (!$cache) {
    done_testing;
    exit;
}
sub memberships {
    my ($id,$file)=@_;
    open my $h,'-|','git','-C',"$cache/drill.git",'show',"$id:$file" or die $!;
    my (%items,%table);
    my $n=0;
    while (<$h>) {
        ++$n;
        %items=() if /^\s*rule = new HashSet</;
        $items{$1}=$n if /^\s*rule\.add\(MinorType\.(\w+)\);/;
        if (/^\s*rules\.put\(MinorType\.(\w+), rule\);/) {
            my $to=$1;
            $table{"$_->$to"}=$items{$_} for keys %items;
            %items=();
        }
    }
    close $h or die $?;
    return \%table;
}

my %desc;
for my $f (glob "$cache/jira/DRILL/*.json") {
    for my $o (@{load_json($f)->{issues}}) {
        my $q=$o->{key};
        next unless $checks{$q};
        is(digest($o->{fields}),$pairs->{$q}{fields_sha256});
        $desc{$q}=$o->{fields}{description};
    }
}
for my $p (@paths) {
    my $q=$p->{issue};
    my ($f,$t,$direct,$reverse)=@{$checks{$q}};
    my @base=map {@$_} observations($desc{$q});
    ok(!grep { /\bcast$t\($f-/ } @base);
    is_deeply(conversions($desc{$q}),[("$f->$t") x 4]);
    my ($file)=$p->{method}=~/^(.+\.java):/;
    my ($old,$new)=map {memberships($_,$file)} @{$pairs->{$q}}{qw(parent fix)};
    is_deeply([@$old{"$f->$t","$t->$f"}],[$direct,$reverse]);
    is_deeply([map {0+exists $new->{$_}} ("$f->$t","$t->$f")],$q eq 'DRILL-2590' ? [1,0] : [0,1]);
}
done_testing;
