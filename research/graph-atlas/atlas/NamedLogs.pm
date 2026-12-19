package NamedLogs;
use strict;
use warnings;
use ApacheFields qw(production);
use Encode qw(encode_utf8);
use Exporter 'import';
our @EXPORT_OK=qw(named_files count_names);
sub count_names {
    my ($base,$qualified,$logs)=@_;
    my @out=(0,0,0);
    for my $l (@$logs) {
        next unless $l=~/(?<![\w\$])\Q$base\E(?!\w)/;
        ++$out[0];
        next unless defined $qualified && $l=~/(?<![\w\$.])\Q$qualified\E(?!\w)/;
        ++$out[1];
        ++$out[2] if $l=~/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b[\t :\]-]+(?:\[[^\]\r\n]{1,120}\]\s*){0,3}\Q$qualified\E(?:\$[\w\$]+)?(?=[\s:\[,(\]-]|$)/;
    }
    return @out;
}
sub git {
    my ($path,@args)=@_;
    open my $h,'-|','git','--no-replace-objects','-C',$path,@args or die $!;
    local $/;
    my $b=<$h>;
    close $h or die "$path @args";
    return $b;
}
sub named_files {
    my ($root,$meta,$pair,$logs)=@_;
    my ($repo,$wave,$parent)=@$meta;
    my (undef,undef,$fix,$count)=@$pair;
    my $dir="$root/$wave/$repo.git";
    my @paths=grep { production($_) } split /\0/,git($dir,'diff-tree','--no-commit-id','--no-renames','--diff-filter=M','-r','-z','--name-only',$parent,$fix);
    die "$fix file count" unless $count==@paths;
    my @files=(0,0,0);
    my @lines=map { encode_utf8($_) } @$logs;
    my $nopackage=0;
    for my $name (@paths) {
        my ($base)=$name=~m{(?:^|/)([^/]+)\.java$};
        next unless grep { /(?<![\w\$])\Q$base\E(?!\w)/ } @lines;
        my $src=git($dir,'cat-file','blob',"$parent:$name");
        my ($package)=$src=~/^\s*package\s+([\w\$.]+)\s*;/m;
        ++$nopackage unless defined $package;
        my @n=count_names($base,defined($package)?"$package.$base":undef,\@lines);
        for my $j (0..2) {++$files[$j] if $n[$j]}
    }
    return ($count,@files,$nopackage);
}
1;
