use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use ReportChannels qw(observations);
use ApacheFields qw(digest production);
use Encode qw(encode_utf8);
use Digest::SHA qw(sha256_hex);
use HTML::Entities qw(decode_entities);
use JSON::PP;

$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my ($w,$wave,$detail)=@ARGV;
die if defined $detail && $detail ne 'detail';
my %contacts;
die unless $wave=~/^(twentieth|twentyfirst|twentysecond)$/;
my $pairs=index_by("results/$wave-pairs.csv","issue");
my $parents=index_by("results/$wave-census.csv","issue");
my $roots=index_by("whole/results/$wave/root-counts.csv","issue");
my $families=index_by("results/$wave-families.csv","prefix");

sub entries {
    my ($k,$r)=@_;
    my ($repo,$parent)=@$r{qw(repo parent)};
    die unless $repo=~/^[\w.-]+$/ && $parent=~/^[a-f0-9]{40}$/;
    open my $h,'-|','git','-C',"$w/$wave/$repo.git",'ls-tree','-rz',$parent or die;
    local $/="\0";
    my (%paths,%by);
    while (<$h>) {
        chomp;
        next unless /^100(?:644|755) blob ([0-9a-f]{40})\t((?:.*\/)?([^\/]+)\.java)\z/s;
        my ($sha,$path,$stem)=($1,$2,$3);
        $paths{$path}=$sha;
        push @{$by{$stem}},$path;
    }
    close $h or die $!;
    die $k unless keys(%paths)==$r->{regular_java} &&
        sha256_hex(join '',map {"$paths{$_}  $_\n"} sort keys %paths) eq $r->{java_manifest_sha256};
    return \%by;
}

sub qualified {
    my ($by,$class,$stem)=@_;
    return () unless $class=~s/\.[^.]+$//;
    $class=~tr{.}{/};
    return grep {m{(?:^|/)\Q$class/$stem.java\E$}} @{$by->{$stem}//[]};
}

sub record {
    my ($k,$source,$name,$line,@matches)=@_;
    for my $p (@matches) {
        my $row=join ',', $k,$source,sha256_hex($p),scalar @matches,production($p,$wave)?1:0,
            length($name)?sha256_hex(encode_utf8($name)):'',$line;
        $contacts{$row}=1;
    }
}

sub mentions {
    my ($k,$channel,$by,$lines)=@_;
    my $s=join "\n",@$lines;
    my (%simple,%full,%explicit);
    while ($s=~/\b([A-Z][A-Za-z0-9_]*)\b/g) {
        next unless @{$by->{$1}//[]}==1 && !$simple{$1};
        $simple{$1}=1;
        record($k,$channel.'_unique','',0,@{$by->{$1}});
    }
    while ($s=~/\b((?:[a-z][A-Za-z0-9_]*\.){2,}([A-Z][A-Za-z0-9_]*))\b/g) {
        my @hits=qualified($by,$1,$2);
        next unless @hits && !$full{$1};
        $full{$1}=1;
        record($k,$channel.'_path','',0,@hits);
    }
    while ($s=~/\b([\w\$]+)\.java\b/g) {
        next unless exists $by->{$1} && !$explicit{$1};
        $explicit{$1}=1;
        record($k,$channel.'_file','',0,@{$by->{$1}});
    }
    return map {scalar keys %$_} \%simple,\%full,\%explicit;
}

my @pages=sort glob "$w/$wave/jira/*/*.json";
die $wave unless @pages;
my %need=map {$_=>1} keys %$pairs;
open my $h,'-|','jq','-c','--argjson','keep',encode_json(\%need),'.issues[]|select($keep[.key])|[.key,.fields]',@pages or die $!;
my %rows;
while (<$h>) {
    my ($k,$fields)=@{decode_json($_)};
    my $p=$pairs->{$k};
    my $r=$parents->{$k};
    my $root=$roots->{$k};
    my ($prefix)=split /-/,$k;
    die $k unless delete($need{$k}) && digest($fields) eq $p->{fields_sha256} &&
        $families->{$prefix}{repo} eq $p->{repo};
    for my $field (qw(repo parent)) {
        die $k unless $p->{$field} eq $r->{$field} && $p->{$field} eq $root->{$field};
    }
    my ($logs,$heads,$frames)=observations($fields->{description});
    die $k unless @$logs==$p->{logs};
    my $by=entries($k,$r);
    my $text=decode_entities(scalar decode_entities($fields->{description}));
    my (%positions,%same,%exact,%at);
    while ($text=~/\bat (?:[\w.\$@\/-]+\/)?([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)\)/gu) {
        $at{join("\t",$1,$2,$3,0+$4)}=1;
    }
    while ($text=~/\b([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)\)/gu) {
        my ($class,$name,$stem,$line)=($1,$2,$3,0+$4);
        next unless $line>0 && $line<2147483648;
        my $strict=$at{join("\t",$class,$name,$stem,$line)};
        $name=(split /[.\$]/,$class)[-1] if $name eq '<init>';
        $name=(split /\$/,$name,-1)[1] if $name=~/^lambda\$/;
        my $id=join "\t",$stem,$name,$line;
        $positions{$id}=1;
        $same{$id}=1 if $by->{$stem};
        my @hits=qualified($by,$class,$stem);
        if (@hits) {
            $exact{$id}=1;
            record($k,$strict?'frame_at':'frame_other',$name,$line,@hits);
        }
    }
    die "$k positions ".keys(%positions)." vs $root->{frames}" unless keys(%positions)==$root->{frames};
    $rows{$k}=join(',', $k,$p->{repo},$families->{$prefix}{audited_separate},@$root{qw(logger stack frames)},
        scalar(keys %same),scalar(keys %exact),scalar(@$logs),scalar(@$heads),scalar(@$frames),
        mentions($k,'log',$by,$logs),mentions($k,'header',$by,$heads));
}
close $h or die $!;
die if keys(%need) || keys(%rows)!=keys(%$roots) || keys(%rows)!=keys(%$parents);
if ($detail) {
    print "issue,source,path_sha256,multiplicity,production,method_sha256,line\n";
    print "$_\n" for sort keys %contacts;
    exit;
}
print "issue,repo,separate,logger,stack,frames,stem,path,logs,headers,structured,log_unique,log_path,log_file,header_unique,header_path,header_file\n";
print "$rows{$_}\n" for sort keys %rows;
