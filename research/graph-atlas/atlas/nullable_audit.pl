use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest production);
use AtlasTables qw(rows index_by);
use ReturnedValue qw(traces);
use NullableReturn qw(propose);
use NamedLogs ();
use JSON::PP;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Time::HiRes qw(usleep);

my ($cache,$wave,$detail,$mode)=@ARGV;
my %counts=(original=>271,ninth=>215,tenth=>180,eleventh=>313,twelfth=>178,thirteenth=>91,fourteenth=>466);
die 'expected cache, intake and output path' unless $detail && $counts{$wave} && (!defined $mode || $mode eq '--inventory');
my $original=$wave eq 'original';
my $root=$original ? $cache : "$cache/$wave";
my $pairs=index_by("results/$wave-pairs.csv",'issue');
die 'wrong intake' unless keys(%$pairs)==$counts{$wave};
my %old=map {$_->{issue}=>$_->{desc_sha256}} grep {$_->{wave} eq 'original'} rows('results/wrapped.csv');
my (%groups,%traces);
for my $k (keys %$pairs) {
    my ($prefix)=split /-/,$k;
    $groups{$original?'all':$prefix}{$k}=1;
}
for my $g (sort keys %groups) {
    my $pattern=$original ? "$root/jira-all-*.json" : "$root/jira/$g/*.json";
    for my $p (sort glob($pattern)) {
        open my $h,'-|','jq','-c','--argjson','ids',encode_json($groups{$g}),
            '.issues[]|select($ids[.key])|[.key,.fields]',$p or die $!;
        while (<$h>) {
            my ($k,$fields)=@{decode_json($_)};
            my $text=$fields->{description}//'';
            die "duplicate $k" if exists $traces{$k};
            die "hash $k" unless $original ? $old{$k} eq sha256_hex(encode_utf8($text)) :
                digest($fields) eq $pairs->{$k}{fields_sha256};
            $traces{$k}=[traces($text)];
        }
        close $h or die $!;
        usleep 120000;
    }
}
die 'missing records' unless keys(%traces)==$counts{$wave};
$ENV{GIT_NO_LAZY_FETCH}=1;
open my $out,'>',$detail or die $!;
print $out $mode ? "issue\trepo\tblob\tfile\n" : "issue\tfile\tblob\tproducer\tdeclaration\tkind\tsink\tline\n";
print "issue,repo,traces,files,producers,nullable\n" unless $mode;
for my $k (sort keys %traces) {
    my $frames=$traces{$k};
    my ($repo,$parent)=@{$pairs->{$k}}{qw(repo parent)};
    my $git="$root/$repo.git";
    my (%files,%proposals);
    if (@$frames) {
        my %names=map { $_->[0][1].'.java'=>1 } @$frames;
        die "parent" unless $parent=~/^[0-9a-f]{40}$/;
        my $tree=NamedLogs::git($git,'ls-tree','-rz',$parent);
        for my $record (split /\0/,$tree) {
            next unless $record=~/^100(?:644|755) blob ([a-f0-9]{40})\t((?:.*\/)?([^\/]+\.java))$/s;
            my ($sha,$path,$stem)=($1,$2,$3);
            next unless $names{$stem} && production($path,$wave);
            die 'tab in path' if $path=~/[\r\n\t]/;
            $files{$path}=$sha;
        }
        usleep 120000;
    }
    for my $path (sort keys %files) {
        my $sha=$files{$path};
        if ($mode) { print $out "$k\t$repo\t$sha\t$path\n"; next }
        my $source=NamedLogs::git($git,'cat-file','blob',$sha);
        for my $t (@$frames) {
            my $a=$t->[0];
            next unless $path=~m{(?:^|/)\Q$a->[1]\E\.java$};
            for my $m (propose($source,$a)) {
                my $key=join("\t",$path,$sha,@$m);
                next if exists $proposals{$key};
                $proposals{$key}=$m->[2] ne 'other';
                print $out "$k\t$key\t$a->[2]\t$a->[3]\n";
            }
        }
        usleep 70000;
    }
    print join(',',$k,$repo,scalar @$frames,scalar keys %files,scalar keys %proposals,
        scalar grep {$_} values %proposals),"\n" unless $mode;
}
close $out or die $!;
