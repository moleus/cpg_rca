use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json digest);
use ReportChannels qw(observations);
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH} = $ENV{GIT_NO_REPLACE_OBJECTS} = 1;

sub conversions {
    my ($text)=@_;
    my ($logs,$headers,$frames)=observations($text);
    my %accepted=map {$_=>1} (@$logs,grep {!/^\s*Suppressed:/} @$headers);
    my @lines=split /\R/,$text;
    my @out;
    for my $i (2..$#lines) {
        next unless $accepted{$lines[$i-2]} && $lines[$i-2] =~ /\bErrors:\s*$/ && $lines[$i-1] =~ /^\s*$/;
        next unless $lines[$i] =~ /^\s*Error in expression at index -?\d+\.\s+Error: Missing function implementation: \[cast([A-Z]\w*)\(([A-Z]\w*)-\w+\)\]\./;
        push @out,"$2->$1";
    }
    return \@out;
}
my $h='[ERROR] Failed. Errors:';
my $d='Error in expression at index -1.  Error: Missing function implementation: [castDEST(SOURCE-REQUIRED)].';
is_deeply(conversions("$h\n\n$d"),['SOURCE->DEST']);
is_deeply(conversions("Errors:\n\n$d"),[]);
is_deeply(conversions("$h\nprose\n$d"),[]);
is_deeply(conversions("$h\n\n[INFO] next\n\n$d"),[]);
is_deeply(conversions("[ERROR] unrelated\n\n$d"),[]);

my $pairs=index_by('results/fourteenth-pairs.csv','issue');
my %checks=('DRILL-2590'=>[qw(BIT BIGINT),154,551,786], 'DRILL-3554'=>[qw(TIME TIMESTAMP),429,404,768]);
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
